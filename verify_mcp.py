import subprocess
import json
import sys

def run_mcp_test():
    # Start the MCP server process
    process = subprocess.Popen(
        ["uv", "run", "python", "mcp_server.py"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=sys.stderr,
        text=True,
        cwd="/Users/jeyaprakashsenguttuvan/Github/mod_openAI"
    )

    # Helper to send JSON-RPC message
    def send_message(msg):
        json_line = json.dumps(msg) + "\n"
        process.stdin.write(json_line)
        process.stdin.flush()

    # Helper to read next JSON-RPC message
    def read_message():
        line = process.stdout.readline()
        if not line:
            return None
        return json.loads(line)

    try:
        # 1. Initialize
        print("Sending initialize...")
        send_message({
            "jsonrpc": "2.0", 
            "id": 1, 
            "method": "initialize", 
            "params": {
                "protocolVersion": "2024-11-05", 
                "capabilities": {}, 
                "clientInfo": {"name": "test", "version": "0.1"}
            }
        })
        
        # Read initialize response
        resp = read_message()
        print("Initialize response:", json.dumps(resp, indent=2))
        
        # Send initialized notification
        send_message({
            "jsonrpc": "2.0",
            "method": "notifications/initialized"
        })

        # 2. List Tools to confirm our tool is there
        print("\nListing tools...")
        send_message({
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/list"
        })
        
        resp = read_message()
        print("List tools response:", json.dumps(resp, indent=2))
        
        tools = resp.get("result", {}).get("tools", [])
        tool_names = [t["name"] for t in tools]
        if "moderate_content" not in tool_names:
            print("FAILED: moderate_content tool not found")
            return

        # 3. Call the tool
        print("\nCalling moderate_content...")
        send_message({
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {
                "name": "moderate_content",
                "arguments": {"text": "I hate you so much, you are terrible."}
            }
        })
        
        resp = read_message()
        print("Call tool response:", json.dumps(resp, indent=2))
        
        # Check result
        if "result" in resp and not resp.get("error"):
            print("SUCCESS: Tool call successful")
        else:
            print("FAILED: Tool call returned error")

    except Exception as e:
        print(f"ERROR: {e}")
    finally:
        process.terminate()

if __name__ == "__main__":
    run_mcp_test()
