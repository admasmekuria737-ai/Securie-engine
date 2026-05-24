# High-Performance Database Ledger & Analytics Engine

An engineering prototype of a **High-Performance Database Ledger & Analytics Engine** implementing an **Asynchronous Log-Structured Storage Architecture**.

The system comprises a fast, low-overhead C++ backend that logs transactional data using packed binary layouts and XOR encryption, paired with a real-time Python-based monitoring engine that streams, decrypts, and visualizes analytical insights directly inside a console dashboard.

---

## System Architecture

The architecture consists of a log-structured writer and a trailing reader, separated by an encrypted append-only log file (`storage/secure_ledger.db`).

```mermaid
graph TD
    A[C++ Database Core] -->|1. Generate Transaction| B(Packed Struct)
    B -->|2. Rotate XOR Cipher| C(Encrypted Payload)
    C -->|3. Append Log & Flush| D[(storage/secure_ledger.db)]
    D -->|4. Read byte-by-byte in real-time| E(Python Tailer Engine)
    E -->|5. Rotate XOR Decryption| F(Decrypted Payload)
    F -->|6. Struct Unpack| G(State Aggregator Engine)
    G -->|7. Draw VT100 Terminal| H[Live Console UI Dashboard]
```

### Key Architectural Concepts
1. **Log-Structured Storage**: Transactions are never modified or deleted. They are strictly appended to the end of the binary log (`secure_ledger.db`). This maximizes write throughput, eliminates lock contention, and provides a perfect historic record.
2. **Rotating XOR Encryption**: A fast, low-overhead rotating 8-byte XOR key obfuscates the binary data on disk, preventing clear-text reads while minimizing CPU overhead.
3. **Real-time Tailer**: The Python frontend acts as a replica/monitoring node. It tails the active database log from byte 0, parsing and reconstructing the database's internal state (aggregations, user node limits, active statuses) on the fly, completely decoupled from the main database process.

---

## Binary Record Storage Layout

Ledger transactions are represented as a fixed-size C/C++ packed structure of exactly **72 bytes** with no compiler-inserted memory padding.

| Field Name | C++ Data Type | Size (Bytes) | Binary Format (Python) | Description |
| :--- | :--- | :--- | :--- | :--- |
| **ID** | `uint64_t` | 8 | `Q` (unsigned long long) | Auto-incrementing Transaction ID |
| **Timestamp**| `uint64_t` | 8 | `Q` (unsigned long long) | Unix system time (seconds) |
| **User ID** | `char[32]` | 32 | `32s` (char array) | Unique user identifier (null-padded) |
| **Amount** | `double` | 8 | `d` (double precision float) | Financial transaction amount |
| **Status** | `char[16]` | 16 | `16s` (char array) | Transaction status (COMPLETED/PENDING/FAILED) |

---

## Directory Structure

```text
secuire-engine/
├── backend/
│   ├── database_core.cpp        # Log-structured transactional record writer
│   └── database_core.exe        # Compiled high-performance binary
├── frontend/
│   ├── monitor_node.py          # Real-time tailing dashboard and state engine
│   └── verify_integrity.py      # Dry-run database structural integrity validator
├── storage/
│   └── secure_ledger.db         # Packed binary append-only database file
└── README.md                    # Technical documentation
```

---

## Setup & Compilation

### Prerequisites
- **C++ Compiler**: Legacied or modern C++ compiler (`g++` or `cl`). Tested with MinGW `g++ 4.9.2+` supporting C++11.
- **Python**: Python 3.8+ (supports Python 3.14.2+). No external dependencies (uses standard library `os`, `sys`, `struct`, `time`, `datetime`).

### 1. Compile the C++ Backend Core
To compile the high-performance binary on Windows, launch a PowerShell terminal and run:

```powershell
# Using the discovered system compiler:
& "C:\Program Files (x86)\Dev-Cpp\MinGW64\bin\g++.exe" -std=c++11 -O3 backend/database_core.cpp -o backend/database_core.exe
```

*For general GCC installations:*
```bash
g++ -std=c++11 -O3 backend/database_core.cpp -o backend/database_core
```

---

## Execution Guide

You can run the engine in two modes: **All-in-One Mode** (recommended for simplicity) or **Decoupled Mode** (demonstrates decoupled network simulation).

### Mode A: All-in-One Execution (Single Terminal)
The Python monitor is equipped with a unified process lifecycle manager. It will automatically detect, launch, and manage the C++ backend core process silently in the background, and terminate it cleanly when you exit.

To launch the entire software pipeline in one command:
```powershell
python -u frontend/monitor_node.py
```
👉 *Observe the dashboard immediately active and generating transactions! Press `Ctrl + C` to stop the entire stack.*

---

### Mode B: Decoupled Execution (Two Terminals)
To run the components as independent decoupled processes (e.g. simulating database and monitoring nodes on separate servers):

1. **Start the C++ Database Core Process** in terminal 1:
   ```powershell
   ./backend/database_core
   ```
2. **Start the Python Analytics Monitor** in terminal 2:
   ```powershell
   python -u frontend/monitor_node.py
   ```

---

## Data Integrity Validation

To execute an engineering-grade dry-run verification of the database, run:
```powershell
python frontend/verify_integrity.py
```
This utility reads `storage/secure_ledger.db` from byte 0, decodes the XOR cipher, unpacks the records, and runs structural assertions (strict ID increment checks, boundary checks, and format verifications) to report a full diagnostic audit of your data.
