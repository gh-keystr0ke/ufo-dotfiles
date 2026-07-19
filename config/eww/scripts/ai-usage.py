#!/usr/bin/env python3
import json
import datetime
import subprocess
import re
import os

def get_px(pct):
    if pct == 0:
        return 144
    w = int(pct * 1.44)
    return max(8, min(144, w))

def get_claude_usage():
    # Run claude -p /usage
    try:
        res = subprocess.run(
            ["/home/ks/.local/bin/claude", "-p", "/usage"],
            capture_output=True, text=True, timeout=10
        )
        if res.returncode == 0:
            stdout = res.stdout
            session_match = re.search(r"Current session:\s*(\d+)%", stdout)
            week_match = re.search(r"Current week.*?:\s*(\d+)%", stdout)
            five = int(session_match.group(1)) if session_match else 0
            seven = int(week_match.group(1)) if week_match else 0
            return five, seven
    except Exception:
        pass
    return 0, 0

def get_codex_usage():
    # Run npx ccusage session --json
    try:
        res = subprocess.run(
            ["npx", "ccusage", "session", "--json"],
            capture_output=True, text=True, timeout=15
        )
        if res.returncode == 0:
            data = json.loads(res.stdout)
            now = datetime.datetime.now(datetime.timezone.utc)
            five_h_tokens = 0.0
            seven_d_tokens = 0.0
            
            sessions = data.get("session", []) if isinstance(data, dict) else data
            if not isinstance(sessions, list):
                sessions = []
                
            for s in sessions:
                if s.get("agent") == "codex":
                    last_act_str = s.get("metadata", {}).get("lastActivity", "")
                    if last_act_str:
                        dt = datetime.datetime.fromisoformat(last_act_str.replace("Z", "+00:00"))
                        diff = now - dt
                        diff_hours = diff.total_seconds() / 3600.0
                        
                        tokens = (
                            s.get("inputTokens", 0) +
                            s.get("outputTokens", 0) +
                            s.get("cacheCreationTokens", 0) +
                            s.get("cacheReadTokens", 0) / 100.0
                        )
                        
                        period = s.get("period", "")
                        match = re.search(r"(\d{4}-\d{2}-\d{2}T\d{2}-\d{2}-\d{2})", period)
                        if match:
                            raw_start = match.group(1)
                            parts = raw_start.split("T")
                            time_part = parts[1].replace("-", ":")
                            start_dt = datetime.datetime.fromisoformat(f"{parts[0]}T{time_part}+00:00")
                            duration_hours = max(0.1, (dt - start_dt).total_seconds() / 3600.0)
                        else:
                            duration_hours = 1.0
                            
                        five_h_fraction = min(1.0, 5.0 / duration_hours)
                        
                        if diff_hours <= 5.0:
                            five_h_tokens += tokens * five_h_fraction
                        elif diff_hours <= duration_hours:
                            overlap = max(0.0, 5.0 - (diff_hours - duration_hours))
                            if overlap > 0:
                                five_h_tokens += tokens * (overlap / duration_hours)
                                
                        if diff_hours <= 168.0:
                            seven_d_tokens += tokens
                            
            five_pct = min(100, int((five_h_tokens / 2000000.0) * 100))
            seven_pct = min(100, int((seven_d_tokens / 15000000.0) * 100))
            return five_pct, seven_pct
    except Exception:
        pass
    return 0, 0

def get_gemini_usage():
    log_path = "/home/ks/.gemini/antigravity-cli/cli.log"
    if not os.path.exists(log_path):
        return 0, 0
        
    try:
        now = datetime.datetime.now()
        five_h_reqs = 0
        seven_d_reqs = 0
        
        # Log timestamp format: I0718 19:33:44.446703
        pattern = re.compile(r"^[IWE](\d{4})\s+(\d{2}:\d{2}:\d{2})")
        
        with open(log_path, "r", errors="ignore") as f:
            for line in f:
                if "googleapis.com/v1internal" in line:
                    match = pattern.match(line)
                    if match:
                        mmdd = match.group(1)
                        hhmmss = match.group(2)
                        # Assume current year
                        year = now.year
                        try:
                            dt = datetime.datetime.strptime(f"{year}{mmdd} {hhmmss}", "%Y%m%d %H:%M:%S")
                            # Handle end of year wrap-around if log is from Dec and now is Jan
                            if dt > now and now.month == 1 and dt.month == 12:
                                dt = dt.replace(year=year-1)
                                
                            diff = now - dt
                            diff_hours = diff.total_seconds() / 3600.0
                            
                            if diff_hours <= 5.0:
                                five_h_reqs += 1
                            if diff_hours <= 168.0:
                                seven_d_reqs += 1
                        except Exception:
                            continue
                            
        five_pct = min(100, int((five_h_reqs / 500.0) * 100))
        seven_pct = min(100, int((seven_d_reqs / 3000.0) * 100))
        return five_pct, seven_pct
    except Exception:
        pass
    return 0, 0

def main():
    c5, c7 = get_claude_usage()
    x5, x7 = get_codex_usage()
    g5, g7 = get_gemini_usage()
    
    result = {
        "claude": {"five": c5, "seven": c7, "five_px": get_px(c5), "seven_px": get_px(c7)},
        "codex": {"five": x5, "seven": x7, "five_px": get_px(x5), "seven_px": get_px(x7)},
        "gemini": {"five": g5, "seven": g7, "five_px": get_px(g5), "seven_px": get_px(g7)}
    }
    
    print(json.dumps(result))

if __name__ == "__main__":
    main()
