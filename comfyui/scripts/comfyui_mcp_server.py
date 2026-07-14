#!/usr/bin/env python3
"""
OpenClaw ComfyUI Skill - MCP Server.

Exposes tools for checking ComfyUI status, querying system statistics,
submitting and polling tasks, extracting execution error details, and
downloading generation outputs.
"""

import os
import sys
import time
import socket
import subprocess
import json
import urllib.request
import urllib.error
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

# Import MCP SDK
from mcp.server.fastmcp import FastMCP

# Initialize FastMCP Server
mcp = FastMCP("ComfyUI MCP Server")


def check_port_listening(port: int, host: str = "127.0.0.1") -> bool:
    """Check if a TCP port is currently listening on the given host."""
    try:
        with socket.create_connection((host, port), timeout=1.0):
            return True
    except (socket.timeout, ConnectionRefusedError, OSError):
        return False


def get_active_port() -> int:
    """
    Check the primary and fallback ComfyUI ports to find which one is active.
    
    Primary port: 8189 (configured in start.sh)
    Fallback port: 8188 (default ComfyUI port)
    """
    if check_port_listening(8189):
        return 8189
    if check_port_listening(8188):
        return 8188
    return 0


def make_request(
    url: str,
    method: str = "GET",
    data: Optional[bytes] = None,
    headers: Optional[Dict[str, str]] = None
) -> tuple[int, bytes]:
    """
    Perform an HTTP request with proxy configuration disabled for localhost.
    
    Returns a tuple of (status_code, response_bytes).
    """
    # Create custom opener with empty ProxyHandler to bypass system proxies for localhost
    proxy_handler = urllib.request.ProxyHandler({})
    opener = urllib.request.build_opener(proxy_handler)
    
    req = urllib.request.Request(url, method=method, data=data, headers=headers or {})
    try:
        with opener.open(req, timeout=15) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()
    except Exception as e:
        raise ConnectionError(f"HTTP request failed: {e}")


def make_request_with_retry(
    url: str,
    method: str = "GET",
    data: Optional[bytes] = None,
    headers: Optional[Dict[str, str]] = None,
    max_retries: int = 3
) -> tuple[int, bytes]:
    """
    Perform an HTTP request with exponential backoff on connection failure.
    """
    delay = 1.0
    for attempt in range(max_retries + 1):
        try:
            return make_request(url, method=method, data=data, headers=headers)
        except Exception as e:
            if attempt == max_retries:
                raise e
            time.sleep(delay)
            delay *= 2.0
    return 0, b""


@mcp.tool()
async def check_comfyui_status() -> Dict[str, Any]:
    """
    Check if ComfyUI is running. If down, start it using the start.sh script.
    
    Port 8189 is checked first (the configured port), then fallback port 8188.
    If the server is started, its stdout and stderr are redirected to a log file
    to prevent subprocess deadlock due to buffer filling.
    """
    active_port = get_active_port()
    if active_port > 0:
        return {
            "status": "running",
            "port": active_port,
            "message": f"ComfyUI is already running on port {active_port}."
        }
    
    # ComfyUI is not running. Let's launch it.
    start_script = "/home/designer/tools/ComfyUI/start.sh"
    log_file = "/home/designer/tools/ComfyUI/comfyui_server.log"
    cwd = "/home/designer/tools/ComfyUI"
    
    if not os.path.exists(start_script):
        return {
            "status": "error",
            "message": f"Startup script not found at expected path: {start_script}"
        }
        
    try:
        os.makedirs(os.path.dirname(log_file), exist_ok=True)
        
        # STABILITY FIX: Redirect stdout and stderr directly to a file in append mode.
        # This prevents process deadlocks caused by internal pipe buffer limits being exceeded,
        # and avoids utilizing subprocess.PIPE!
        log_handle = open(log_file, "a")
        subprocess.Popen(
            [start_script],
            stdout=log_handle,
            stderr=log_handle,
            cwd=cwd,
            start_new_session=True  # keeps the server running independently of the MCP session
        )
        # Note: We do not close the log_handle immediately in the parent since Popen retains it,
        # but in Python Popen takes care of the file descriptor in the child.
    except Exception as e:
        return {
            "status": "error",
            "message": f"Failed to start ComfyUI server process: {e}"
        }
        
    # Poll for the server to bind to port 8189 or 8188 (up to 45 seconds)
    timeout = 45
    start_time = time.time()
    while time.time() - start_time < timeout:
        active_port = get_active_port()
        if active_port > 0:
            return {
                "status": "started",
                "port": active_port,
                "message": f"ComfyUI started successfully and is now running on port {active_port}."
            }
        time.sleep(2)
        
    return {
        "status": "failed_to_bind",
        "message": "ComfyUI background process started, but failed to bind to port 8189 or 8188 within 45 seconds."
    }


@mcp.tool()
async def get_comfyui_stats() -> Dict[str, Any]:
    """
    Connect to the ComfyUI '/system_stats' endpoint and retrieve hardware/system states (VRAM, CPU, etc.).
    """
    active_port = get_active_port()
    if not active_port:
        return {
            "status": "offline",
            "message": "ComfyUI server is currently offline."
        }
        
    url = f"http://127.0.0.1:{active_port}/system_stats"
    try:
        status, content = make_request_with_retry(url)
        if status == 200:
            return {
                "status": "success",
                "stats": json.loads(content.decode("utf-8"))
            }
        else:
            return {
                "status": "error",
                "message": f"Failed to fetch system stats. HTTP status code: {status}"
            }
    except Exception as e:
        return {
            "status": "error",
            "message": f"Error retrieving system stats: {e}"
        }


@mcp.tool()
async def submit_comfyui_task(workflow: Dict[str, Any]) -> Dict[str, Any]:
    """
    Submit a fully-formed API format JSON workflow to the '/prompt' POST endpoint.
    Returns the generated prompt_id.
    """
    active_port = get_active_port()
    if not active_port:
        return {
            "status": "offline",
            "message": "ComfyUI server is offline. Cannot submit task."
        }
        
    # Standardize payload structure to ensure ComfyUI API compatibility
    if "prompt" in workflow:
        payload = workflow
    else:
        prompt_data = {}
        if "nodes" in workflow:
            # Handle UI format wrapper if somehow passed
            prompt_data = workflow
        else:
            # Extract valid node IDs
            for key, value in workflow.items():
                if key.isdigit():
                    prompt_data[key] = value
            if not prompt_data:
                prompt_data = workflow
        payload = {"prompt": prompt_data}
        
    data = json.dumps(payload).encode("utf-8")
    url = f"http://127.0.0.1:{active_port}/prompt"
    
    try:
        status, content = make_request(
            url,
            method="POST",
            data=data,
            headers={"Content-Type": "application/json"}
        )
        
        if status == 200:
            res = json.loads(content.decode("utf-8"))
            return {
                "status": "success",
                "prompt_id": res.get("prompt_id"),
                "number": res.get("number"),
                "message": f"Workflow submitted successfully. Prompt ID: {res.get('prompt_id')}"
            }
        else:
            return {
                "status": "error",
                "code": status,
                "message": f"Failed to submit task. HTTP status {status}: {content.decode('utf-8', errors='ignore')}"
            }
    except Exception as e:
        return {
            "status": "error",
            "message": f"Error during task submission: {e}"
        }


@mcp.tool()
async def poll_comfyui_task(prompt_id: str) -> Dict[str, Any]:
    """
    Poll the ComfyUI queue and history to determine task status.
    
    Utilizes exponential backoff internally to tolerate temporary connection glitches.
    Returns status ('completed', 'failed', 'running', 'pending', or 'unknown') and current queue position.
    """
    active_port = get_active_port()
    if not active_port:
        return {
            "status": "offline",
            "message": "ComfyUI server is offline."
        }
        
    # 1. Check history first to see if task is completed
    history_url = f"http://127.0.0.1:{active_port}/history/{prompt_id}"
    try:
        h_status, h_content = make_request_with_retry(history_url)
        if h_status == 200:
            history_data = json.loads(h_content.decode("utf-8"))
            if prompt_id in history_data:
                task_details = history_data[prompt_id]
                status_info = task_details.get("status", {})
                completed = status_info.get("completed", False)
                
                # Check if there was an execution error
                has_error = False
                messages = status_info.get("messages", [])
                for msg in messages:
                    if isinstance(msg, list) and len(msg) > 0 and msg[0] == "execution_error":
                        has_error = True
                        break
                        
                return {
                    "status": "completed" if not has_error else "failed",
                    "completed": True,
                    "has_error": has_error,
                    "outputs": task_details.get("outputs", {}),
                    "message": "Task execution has completed." if not has_error else "Task execution completed with errors."
                }
    except Exception:
        # Ignore errors and proceed to checking the queue (fallback/temporary glitch recovery)
        pass

    # 2. Check current queue status
    queue_url = f"http://127.0.0.1:{active_port}/queue"
    try:
        q_status, q_content = make_request_with_retry(queue_url)
        if q_status == 200:
            queue_data = json.loads(q_content.decode("utf-8"))
            
            # Check if task is currently executing
            running_tasks = queue_data.get("queue_running", [])
            for task in running_tasks:
                if len(task) > 1 and task[1] == prompt_id:
                    return {
                        "status": "running",
                        "completed": False,
                        "queue_position": 0,
                        "message": "Task is currently running."
                    }
                    
            # Check if task is waiting in queue
            pending_tasks = queue_data.get("queue_pending", [])
            for idx, task in enumerate(pending_tasks):
                if len(task) > 1 and task[1] == prompt_id:
                    return {
                        "status": "pending",
                        "completed": False,
                        "queue_position": idx + 1,
                        "message": f"Task is pending in queue. Position: {idx + 1}"
                    }
                    
            # If not in active queue and not in history, state is unknown.
            return {
                "status": "unknown",
                "completed": False,
                "message": "Task is not present in queue or history records. It may have failed validation or been cancelled."
            }
        else:
            return {
                "status": "error",
                "message": f"Failed to poll queue status. HTTP status: {q_status}"
            }
    except Exception as e:
        return {
            "status": "error",
            "message": f"Error polling task queue status: {e}"
        }


@mcp.tool()
async def get_task_error(prompt_id: str) -> Dict[str, Any]:
    """
    Extract precise failure information (OutOfMemory, missing model/checkpoint,
    missing node implementation, etc.) from ComfyUI history metadata for a failed task.
    """
    active_port = get_active_port()
    if not active_port:
        return {
            "error_found": False,
            "message": "ComfyUI server is offline."
        }
        
    url = f"http://127.0.0.1:{active_port}/history/{prompt_id}"
    try:
        status, content = make_request_with_retry(url)
        if status != 200:
            return {
                "error_found": False,
                "message": f"Failed to fetch history for error extraction. HTTP status: {status}"
            }
            
        history_data = json.loads(content.decode("utf-8"))
        if prompt_id not in history_data:
            return {
                "error_found": False,
                "message": f"No history records found for prompt ID: {prompt_id}"
            }
            
        task_details = history_data[prompt_id]
        status_info = task_details.get("status", {})
        messages = status_info.get("messages", [])
        
        errors = []
        for msg in messages:
            if isinstance(msg, list) and len(msg) > 1 and msg[0] == "execution_error":
                err_info = msg[1]
                node_id = err_info.get("node_id")
                node_type = err_info.get("node_type")
                exception_message = err_info.get("exception_message", "")
                exception_type = err_info.get("exception_type", "")
                
                # Classify the exception
                classification = "General Execution Error"
                exc_msg_lower = exception_message.lower()
                
                if "out of memory" in exc_msg_lower or "cuda out of memory" in exc_msg_lower or "oom" in exc_msg_lower:
                    classification = "OutOfMemory (VRAM Error)"
                elif "checkpoint" in exc_msg_lower or "ckpt" in exc_msg_lower or "model not found" in exc_msg_lower:
                    classification = "Missing Checkpoint/Model"
                elif "node" in exc_msg_lower or "not found" in exc_msg_lower:
                    classification = "Missing Node/Dependency"
                    
                errors.append({
                    "node_id": node_id,
                    "node_type": node_type,
                    "exception_type": exception_type,
                    "exception_message": exception_message,
                    "classification": classification
                })
                
        if errors:
            return {
                "error_found": True,
                "errors": errors,
                "summary": f"Detected {len(errors)} execution error(s). Primary failure type: {errors[0]['classification']}"
            }
        else:
            return {
                "error_found": False,
                "message": "No explicit execution error records found in history messages."
            }
            
    except Exception as e:
        return {
            "error_found": False,
            "message": f"Error extracting task error details: {e}"
        }


@mcp.tool()
async def download_and_save_result(
    prompt_id: str,
    output_dir: str,
    filename_prefix: str = ""
) -> Dict[str, Any]:
    """
    Locate and download generated media files (images, gifs, or videos)
    for a prompt_id and save them to the specified output folder.
    """
    active_port = get_active_port()
    if not active_port:
        return {
            "status": "offline",
            "message": "ComfyUI server is offline."
        }
        
    url = f"http://127.0.0.1:{active_port}/history/{prompt_id}"
    try:
        status, content = make_request_with_retry(url)
        if status != 200:
            return {
                "status": "error",
                "message": f"Failed to fetch task history for media extraction. HTTP status: {status}"
            }
            
        history_data = json.loads(content.decode("utf-8"))
        if prompt_id not in history_data:
            return {
                "status": "error",
                "message": f"No history found for prompt_id: {prompt_id}"
            }
            
        prompt_data = history_data[prompt_id]
        outputs = prompt_data.get("outputs", {})
        
        saved_files = []
        os.makedirs(output_dir, exist_ok=True)
        
        # Iterate over all node outputs and extract media lists
        for node_id, node_output in outputs.items():
            for media_key in ["images", "gifs", "videos", "files"]:
                if media_key in node_output:
                    for item in node_output[media_key]:
                        filename = item.get("filename")
                        subfolder = item.get("subfolder", "")
                        folder_type = item.get("type", "output")
                        
                        if not filename:
                            continue
                            
                        view_url = f"http://127.0.0.1:{active_port}/view?filename={filename}&subfolder={subfolder}&type={folder_type}"
                        
                        try:
                            v_status, v_content = make_request_with_retry(view_url)
                            if v_status == 200:
                                # Apply optional filename prefix prefix
                                target_name = f"{filename_prefix}_{filename}" if filename_prefix else filename
                                target_path = Path(output_dir) / target_name
                                
                                with open(target_path, "wb") as f:
                                    f.write(v_content)
                                    
                                saved_files.append(str(target_path.resolve()))
                        except Exception as dl_err:
                            # Proceed even if a single item fails
                            pass
                            
        if saved_files:
            return {
                "status": "success",
                "saved_files": saved_files,
                "message": f"Successfully downloaded {len(saved_files)} generated file(s) to {output_dir}."
            }
        else:
            return {
                "status": "error",
                "message": "Task was completed, but no generated media outputs were found or could be downloaded."
            }
            
    except Exception as e:
        return {
            "status": "error",
            "message": f"Error downloading generation results: {e}"
        }


if __name__ == "__main__":
    # Start the MCP server using standard stdin/stdout transport channel
    mcp.run()
