import os
import sys
import struct
import datetime

# Record specifications matching backend/database_core.cpp packing (72 bytes)
RECORD_FORMAT = "<QQ32sd16s"
RECORD_SIZE = 72
XOR_KEY = b'\x5A\xA5\xFF\x00\x1F\xE0\x8B\xC4'

def decrypt(data_bytes):
    decrypted = bytearray(data_bytes)
    for i in range(len(decrypted)):
        decrypted[i] ^= XOR_KEY[i % 8]
    return bytes(decrypted)

def parse_record(decrypted_bytes):
    try:
        tx_id, timestamp, user_id_raw, amount, status_raw = struct.unpack(RECORD_FORMAT, decrypted_bytes)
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
        print(f"[-] Parsing error: {e}")
        return None

def main():
    # Enforce UTF-8 output
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except AttributeError:
        pass

    db_path = "storage/secure_ledger.db"
    print("==================================================================")
    print("      SECURE ENGINE - END-TO-END DATA INTEGRITY VERIFIER          ")
    print("==================================================================")
    
    if not os.path.exists(db_path):
        print(f"[-] Database file not found at: {db_path}")
        sys.exit(1)
        
    file_size = os.path.getsize(db_path)
    print(f"[+] Found database file: {db_path}")
    print(f"[+] Total file size: {file_size} bytes")
    
    if file_size % RECORD_SIZE != 0:
        print(f"[WARNING] File size is not a multiple of record size ({RECORD_SIZE} bytes)!")
        print(f"[WARNING] Excess trailing bytes: {file_size % RECORD_SIZE}")
        
    total_records = file_size // RECORD_SIZE
    print(f"[+] Expected records: {total_records}")
    print("[*] Decrypting and validating all records...\n")
    
    records = []
    failed_parses = 0
    assertion_failures = []
    
    with open(db_path, "rb") as f:
        for idx in range(total_records):
            record_bytes = f.read(RECORD_SIZE)
            if len(record_bytes) != RECORD_SIZE:
                print(f"[-] Premature EOF at record index {idx}")
                break
                
            decrypted = decrypt(record_bytes)
            tx = parse_record(decrypted)
            
            if not tx:
                failed_parses += 1
                continue
                
            # Run structural assertions
            try:
                # 1. ID check (should match index + 1 or be strictly sequential)
                if len(records) > 0:
                    assert tx["id"] == records[-1]["id"] + 1, f"ID sequence broken! Got {tx['id']}, expected {records[-1]['id'] + 1}"
                
                # 2. Timestamp check (should be a reasonable Unix timestamp)
                assert tx["timestamp"] > 1700000000, f"Timestamp looks corrupted: {tx['timestamp']}"
                
                # 3. User ID check
                assert tx["user_id"].startswith("USER_NODE_"), f"Invalid user ID prefix: '{tx['user_id']}'"
                
                # 4. Amount check
                assert tx["amount"] >= 0.0, f"Negative transaction amount: {tx['amount']}"
                
                # 5. Status check
                assert tx["status"] in ["COMPLETED", "PENDING", "FAILED"], f"Invalid transaction status: '{tx['status']}'"
                
            except AssertionError as ae:
                assertion_failures.append(f"Record #{idx} (TX ID {tx.get('id', 'N/A')}): {ae}")
                
            records.append(tx)
            
    # Computations
    total_volume = sum(r["amount"] for r in records)
    unique_users = len(set(r["user_id"] for r in records))
    
    status_counts = {"COMPLETED": 0, "PENDING": 0, "FAILED": 0}
    for r in records:
        status_counts[r["status"]] = status_counts.get(r["status"], 0) + 1
        
    print("------------------------------------------------------------------")
    print("                     INTEGRITY ASSERTION REPORT                   ")
    print("------------------------------------------------------------------")
    print(f" ▸ Total Records Decoded    : {len(records)} / {total_records}")
    print(f" ▸ Parser Failures          : {failed_parses}")
    print(f" ▸ Assertion Violations     : {len(assertion_failures)}")
    
    if assertion_failures:
        print("\n[!] DETECTED ASSERTION VIOLATIONS:")
        for fail in assertion_failures[:10]:
            print(f"   - {fail}")
        if len(assertion_failures) > 10:
            print(f"   ... and {len(assertion_failures) - 10} more.")
    else:
        print(f"\n[✔] SUCCESS: All {len(records)} records successfully passed 100% of the integrity assertions!")
        print("    No sequence breaks, no memory corruptions, and no invalid states.")
        
    print("\n------------------------------------------------------------------")
    print("                     AGGREGATION SUMMARY                           ")
    print("------------------------------------------------------------------")
    print(f" ▸ Total Ledger Volume      : ${total_volume:,.2f}")
    print(f" ▸ Average Ticket Size      : ${total_volume/len(records):,.2f}" if records else " ▸ Average Ticket Size      : $0.00")
    print(f" ▸ Unique Active User Nodes : {unique_users}")
    print(f" ▸ Status Breakdown         :")
    for status, count in status_counts.items():
        pct = (count / len(records) * 100) if records else 0.0
        print(f"    - {status:<12}: {count:<5} ({pct:.1f}%)")
        
    if records:
        print("\n------------------------------------------------------------------")
        print("                     SAMPLE DECRYPTED RECORDS                     ")
        print("------------------------------------------------------------------")
        # Print first 3 and last 3 records
        sample_indices = []
        if len(records) <= 6:
            sample_indices = list(range(len(records)))
        else:
            sample_indices = [0, 1, 2, -3, -2, -1]
            
        for i, idx in enumerate(sample_indices):
            if i == 3 and len(records) > 6:
                print("   ... [intermediate records omitted] ...")
            r = records[idx]
            dt = datetime.datetime.fromtimestamp(r['timestamp']).strftime('%Y-%m-%d %H:%M:%S')
            print(f"   [{dt}] TX #{r['id']:05d} | Node: {r['user_id']:<15} | Amt: ${r['amount']:,.2f} | Status: {r['status']}")
            
    print("==================================================================")

if __name__ == "__main__":
    main()
