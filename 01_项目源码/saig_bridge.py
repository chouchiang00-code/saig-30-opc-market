"""Optional contest adapter. Called only after this request's explicit consent."""
import json
import os
import sys
from pathlib import Path


def run():
    adapter = Path(sys.argv[1]).resolve()
    if adapter.name != "saig_tools.py" or not adapter.is_file():
        return {"ok":False,"code":"NOT_CONFIGURED"}
    sys.path.insert(0,str(adapter.parent))
    if os.name=="nt":
        os.environ.pop("SAIG_API_KEY",None)
    from saig_client import ask, SaigError
    from saig_usage import metered
    args = json.load(sys.stdin.buffer)
    if args.get("allow_cloud") is not True or args.get("order") != 30:
        return {"ok":False,"code":"OFFLINE_ONLY"}
    try:
        return metered(ask)(args["text"],order=30,allow_cloud=True,model="qwen4-max",timeout=7)
    except SaigError as e:
        return {"ok":False,"code":e.code}


if __name__=="__main__":
    try:
        outcome=run()
    except Exception:
        outcome={"ok":False,"code":"NOT_AVAILABLE"}
    sys.stdout.buffer.write(json.dumps(outcome,ensure_ascii=False).encode())

