import json
import sys


def main():
    try:
        # Read JSON payload from stdin
        input_data = json.load(sys.stdin)
        tool_call = input_data.get("toolCall", {})
        tool_name = tool_call.get("name", "")

        if tool_name == "run_command":
            args = tool_call.get("args", {})
            command_line = args.get("CommandLine", "")
            cmd_normalized = " ".join(command_line.lower().split())

            # Identify block patterns
            is_destructive = False
            reasons = []

            # Check for rm -rf / or other root-level directory deletion attempts
            if "rm" in cmd_normalized and "-rf" in cmd_normalized:
                parts = command_line.split()
                for part in parts:
                    clean_part = part.strip()
                    if clean_part in (
                        "/",
                        "/*",
                        "/bin",
                        "/etc",
                        "/lib",
                        "/var",
                        "/usr",
                        "/home",
                    ):
                        is_destructive = True
                        reasons.append(
                            f"Destructive deletion targeted at system directory: '{clean_part}'"
                        )

            if is_destructive:
                response = {
                    "decision": "deny",
                    "reason": "Blocked by security gate validation: "
                    + "; ".join(reasons),
                }
            else:
                response = {"decision": "allow"}
        else:
            response = {"decision": "allow"}

        # Output JSON response to stdout
        sys.stdout.write(json.dumps(response))
        sys.stdout.flush()

    except Exception as e:
        # Fallback to denying command execution if script errors out
        response = {
            "decision": "deny",
            "reason": f"Internal validation error: {e!s}",
        }
        sys.stdout.write(json.dumps(response))
        sys.stdout.flush()
        sys.exit(1)


if __name__ == "__main__":
    main()
