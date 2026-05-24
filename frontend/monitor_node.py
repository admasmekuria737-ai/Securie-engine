import os
import sys
import time
import struct
import datetime
import subprocess

# Record specifications matching backend/database_core.cpp packing (72 bytes)
# C++ Layout:
# - uint64_t id (8 bytes) -> Q
# - uint64_t timestamp (8 bytes) -> Q
# - char user_id[32] (32 bytes) -> 32s
# - double amount (8 bytes) -> d
# - char status[16] (16 bytes) -> 16s
# Format: <QQ32sd16s (little endian, packed, no padding)
RECORD_FORMAT = "<QQ32sd16s"
RECORD_SIZE = 72

# Rotating XOR key
XOR_KEY = b'\x5A\xA5\xFF\x00\x1F\xE0\x8B\xC4'

def decrypt(data_bytes):
    """Decrypt the 72-byte buffer using a rotating XOR key."""
    decrypted = bytearray(data_bytes)
    for i in range(len(decrypted)):
        decrypted[i] ^= XOR_KEY[i % 8]
    return bytes(decrypted)

def parse_record(decrypted_bytes):
    """Unpack binary data and strip null characters from strings."""
    try:
        tx_id, timestamp, user_id_raw, amount, status_raw = struct.unpack(RECORD_FORMAT, decrypted_bytes)
        
        # Decode and strip trailing null bytes
        user_id = user_id_raw.split(b'\x00')[0].decode('utf-8', errors='replace')
        status = status_raw.split(b'\x00')[0].decode('utf-8', errors='replace')
        
        return {
            "id": tx_id,
            "timestamp": timestamp,
            "user_id": user_id,
            "amount": amount,
            "status": status
        }
    except Exception as e:
        return None

def format_currency(val):
    return f"${val:,.2f}"

def draw_dashboard(stats, recent_txs, file_path):
    """Draw a beautiful, non-flickering analytics dashboard in the console."""
    # Terminal formatting codes
    CLEAR = "\033[H\033[J"
    RESET = "\033[0m"
    BOLD = "\033[1m"
    CYAN = "\033[36m"
    GREEN = "\033[32m"
    YELLOW = "\033[33m"
    RED = "\033[31m"
    BLUE = "\033[34m"
    GRAY = "\033[90m"
    
    # Get file details
    try:
        file_size_bytes = os.path.getsize(file_path)
        file_size_str = f"{file_size_bytes / 1024:.2f} KB"
    except OSError:
        file_size_str = "0.00 KB"

    # Aggregations
    total_tx = stats["total_tx"]
    total_vol = stats["total_volume"]
    avg_vol = total_vol / total_tx if total_tx > 0 else 0.0
    unique_users = len(stats["user_nodes"])
    
    # Top User Nodes calculation
    sorted_users = sorted(stats["user_nodes"].items(), key=lambda x: x[1]["volume"], reverse=True)[:5]
    
    # Status metrics
    statuses = stats["statuses"]
    comp_cnt = statuses.get("COMPLETED", 0)
    pend_cnt = statuses.get("PENDING", 0)
    fail_cnt = statuses.get("FAILED", 0)
    
    comp_pct = (comp_cnt / total_tx * 100) if total_tx > 0 else 0
    pend_pct = (pend_cnt / total_tx * 100) if total_tx > 0 else 0
    fail_pct = (fail_cnt / total_tx * 100) if total_tx > 0 else 0

    lines = []
    lines.append(f"{CYAN}{BOLD}┌──────────────────────────────────────────────────────────────────────────────┐{RESET}")
    lines.append(f"{CYAN}{BOLD}│              SECURE ENGINE - REAL-TIME LEDGER ANALYTICS                      │{RESET}")
    lines.append(f"{CYAN}{BOLD}└──────────────────────────────────────────────────────────────────────────────┘{RESET}")
    
    status_indicator = f"{GREEN}{BOLD}● ACTIVE / STREAMING{RESET}" if total_tx > 0 else f"{YELLOW}{BOLD}○ WAITING FOR DATA{RESET}"
    lines.append(f" {BOLD}STATUS:{RESET} {status_indicator} | {BOLD}DB:{RESET} {file_path} ({file_size_str}) | {BOLD}TX RATE:{RESET} ~1.25/sec")
    lines.append(f"{GRAY}────────────────────────────────────────────────────────────────────────────────{RESET}")
    
    lines.append(f" {CYAN}{BOLD}[★] SYSTEM ENGINE METRICS{RESET}")
    lines.append(f"  {BLUE}▸ Total Transactions :{RESET} {BOLD}{total_tx}{RESET}")
    lines.append(f"  {BLUE}▸ Total Ledger Volume:{RESET} {GREEN}{BOLD}{format_currency(total_vol)}{RESET}")
    lines.append(f"  {BLUE}▸ Average Ticket Size:{RESET} {BOLD}{format_currency(avg_vol)}{RESET}")
    lines.append(f"  {BLUE}▸ Unique User Nodes  :{RESET} {YELLOW}{BOLD}{unique_users}{RESET}")
    lines.append("")
    
    lines.append(f" {CYAN}{BOLD}[👤] TOP 5 USER NODES BY VALUE{RESET}")
    if not sorted_users:
        lines.append(f"  {GRAY}(No transactions recorded yet){RESET}")
    for idx, (user, user_data) in enumerate(sorted_users, 1):
        lines.append(f"  {GRAY}{idx}.{RESET} {user:<18} : {GREEN}{format_currency(user_data['volume']):<12}{RESET} ({user_data['count']} tx)")
    lines.append("")
    
    lines.append(f" {CYAN}{BOLD}[▰] LEDGER STATE DISTRIBUTION{RESET}")
    
    # Mini ascii progress bar helper
    def make_bar(pct, color):
        filled_len = int(pct / 2.5)  # Max length 40
        empty_len = 40 - filled_len
        bar_str = color + "█" * filled_len + GRAY + "░" * empty_len + RESET
        return bar_str

    lines.append(f"  {GREEN}▸ COMPLETED{RESET} : {comp_cnt:<5} ({comp_pct:5.1f}%)  [{make_bar(comp_pct, GREEN)}]")
    lines.append(f"  {YELLOW}▸ PENDING  {RESET} : {pend_cnt:<5} ({pend_pct:5.1f}%)  [{make_bar(pend_pct, YELLOW)}]")
    lines.append(f"  {RED}▸ FAILED   {RESET} : {fail_cnt:<5} ({fail_pct:5.1f}%)  [{make_bar(fail_pct, RED)}]")
    lines.append("")
    
    lines.append(f" {CYAN}{BOLD}[🗂] LIVE TRANSACTION STREAM (Decrypted XOR Payload){RESET}")
    if not recent_txs:
        lines.append(f"  {GRAY}(Awaiting incoming ledger stream...){RESET}")
    else:
        for tx in recent_txs:
            dt = datetime.datetime.fromtimestamp(tx['timestamp']).strftime('%H:%M:%S')
            stat_color = GREEN if tx['status'] == 'COMPLETED' else (YELLOW if tx['status'] == 'PENDING' else RED)
            lines.append(
                f"  {GRAY}[{dt}]{RESET} "
                f"{BOLD}TX: {tx['id']:05d}{RESET} | "
                f"NODE: {tx['user_id']:<15} | "
                f"AMT: {GREEN}{format_currency(tx['amount']):<11}{RESET} | "
                f"STAT: {stat_color}{tx['status']:<10}{RESET}"
            )
            
    # Draw screen
    # Use ANSI home sequence to prevent flickering if redraw is continuous
    sys.stdout.write(CLEAR + "\n".join(lines) + "\n")
    sys.stdout.flush()

def main():
    # Enforce UTF-8 stdout to avoid UnicodeEncodeError on Windows
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except AttributeError:
        # Fallback for old python versions if reconfigure doesn't exist
        pass
        
    # Make sure terminal supports ANSI on Windows if run from cmd or standard shell
    if os.name == 'nt':
        os.system('') # Enables VT100 console mode in Windows
        
    db_path = "storage/secure_ledger.db"
    
    # Initialize Aggregation Stats
    stats = {
        "total_tx": 0,
        "total_volume": 0.0,
        "user_nodes": {}, # "user_id" -> {"volume": 0.0, "count": 0}
        "statuses": {
            "COMPLETED": 0,
            "PENDING": 0,
            "FAILED": 0
        }
    }
    recent_txs = [] # sliding window of last 8 transactions
    
    print(f"[*] Starting Monitor Node...")
    print(f"[*] Waiting for DB file at: {db_path} ...")
    
    while not os.path.exists(db_path):
        time.sleep(0.5)
        
    # Open file and begin streaming
    with open(db_path, "rb") as f:
        buffer = bytearray()
        draw_dashboard(stats, recent_txs, db_path)
        
        while True:
            chunk = f.read(4096)
            if chunk:
                buffer.extend(chunk)
                updated = False
                while len(buffer) >= RECORD_SIZE:
                    record_bytes = buffer[:RECORD_SIZE]
                    del buffer[:RECORD_SIZE]
                    
                    # Decrypt and parse
                    decrypted = decrypt(record_bytes)
                    tx = parse_record(decrypted)
                    
                    if tx:
                        # Update aggregations
                        stats["total_tx"] += 1
                        stats["total_volume"] += tx["amount"]
                        
                        user = tx["user_id"]
                        if user not in stats["user_nodes"]:
                            stats["user_nodes"][user] = {"volume": 0.0, "count": 0}
                        stats["user_nodes"][user]["volume"] += tx["amount"]
                        stats["user_nodes"][user]["count"] += 1
                        
                        status = tx["status"]
                        stats["statuses"][status] = stats["statuses"].get(status, 0) + 1
                        
                        # Add to recent tx sliding window
                        recent_txs.insert(0, tx)
                        if len(recent_txs) > 8:
                            recent_txs.pop()
                            
                        updated = True
                
                if updated:
                    draw_dashboard(stats, recent_txs, db_path)
            else:
                time.sleep(0.1)

if __name__ == "__main__":
    backend_process = None
    try:
        # Automatically launch backend C++ database core if compiled
        backend_exe = os.path.join("backend", "database_core.exe" if os.name == 'nt' else "database_core")
        if os.path.exists(backend_exe):
            try:
                abs_backend_exe = os.path.abspath(backend_exe)
                abs_cwd = os.path.abspath(".")
                backend_process = subprocess.Popen(
                    [abs_backend_exe],
                    cwd=abs_cwd,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL
                )
            except Exception as e:
                print(f"[-] Error spawning backend process: {e}")
                pass

        main()
    except KeyboardInterrupt:
        print("\n\n[!] Real-time monitor node stopped by user.")
    finally:
        # Clean shutdown of the backend engine subprocess
        if backend_process:
            try:
                backend_process.terminate()
                backend_process.wait(timeout=2)
            except Exception:
                pass
        sys.exit(0)
