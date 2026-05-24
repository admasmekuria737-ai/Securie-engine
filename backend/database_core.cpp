#include <iostream>
#include <fstream>
#include <chrono>
#include <thread>
#include <cstring>
#include <random>
#include <cstdint>
#include <iomanip>

#ifdef _WIN32
#include <direct.h>  // For _mkdir on Windows
#else
#include <sys/stat.h> // For mkdir on Unix
#endif

// Ensure packing to exactly 72 bytes
#pragma pack(push, 1)
struct LedgerTransaction {
    uint64_t id;
    uint64_t timestamp;
    char user_id[32];
    double amount;
    char status[16];
};
#pragma pack(pop)

// Rotating XOR encryption/decryption key
const uint8_t XOR_KEY[8] = {0x5A, 0xA5, 0xFF, 0x00, 0x1F, 0xE0, 0x8B, 0xC4};

// Low-overhead bitwise XOR in-place cipher
void xor_cipher(uint8_t* data, size_t size) {
    for (size_t i = 0; i < size; ++i) {
        data[i] ^= XOR_KEY[i % 8];
    }
}

int main(int argc, char* argv[]) {
    std::cout << "========================================================\n";
    std::cout << "  HIGH-PERFORMANCE DATABASE LEDGER & ANALYTICS ENGINE   \n";
    std::cout << "  [Log-Structured Storage Engine - Core Backend Active]  \n";
    std::cout << "========================================================\n\n";

    // Create the storage folder if it does not exist
#ifdef _WIN32
    _mkdir("storage");
#else
    mkdir("storage", 0777);
#endif

    std::string db_path = "storage/secure_ledger.db";
    std::ofstream out_file(db_path, std::ios::binary | std::ios::app);
    if (!out_file.is_open()) {
        std::cerr << "[-] Failed to open database file: " << db_path << std::endl;
        return 1;
    }

    std::cout << "[+] Appending logs to: " << db_path << "\n";
    std::cout << "[+] Packed struct size: " << sizeof(LedgerTransaction) << " bytes\n";
    std::cout << "[+] XOR Encryption active\n\n";

    // Seed and random setup
    std::random_device rd;
    std::mt19937 gen(rd());
    std::uniform_int_distribution<int> user_dist(1000, 1025); // ~26 unique users
    std::uniform_real_distribution<double> amount_dist(10.0, 5000.0);
    std::uniform_int_distribution<int> status_dist(0, 100);

    uint64_t tx_id = 1;

    // Resuming transaction ID logic from existing db size
    std::ifstream in_file(db_path, std::ios::binary | std::ios::ate);
    if (in_file.is_open()) {
        std::streamsize file_size = in_file.tellg();
        if (file_size >= (std::streamsize)sizeof(LedgerTransaction)) {
            tx_id = (file_size / sizeof(LedgerTransaction)) + 1;
            std::cout << "[*] Database contains existing data. Resuming at TX ID: " << tx_id << "\n";
        }
        in_file.close();
    }

    std::cout << "[*] Starting live transaction generation. Press Ctrl+C to stop.\n";
    std::cout << "-------------------------------------------------------------------------\n";
    std::cout << std::left 
              << std::setw(10) << "TX_ID" 
              << std::setw(20) << "USER_ID" 
              << std::setw(15) << "AMOUNT" 
              << std::setw(15) << "STATUS" 
              << "TIMESTAMP\n";
    std::cout << "-------------------------------------------------------------------------\n";

    while (true) {
        LedgerTransaction tx;
        std::memset(&tx, 0, sizeof(LedgerTransaction)); // Safe memory initialization

        tx.id = tx_id++;
        tx.timestamp = std::chrono::duration_cast<std::chrono::seconds>(
            std::chrono::system_clock::now().time_since_epoch()
        ).count();

        // Safe truncation and copying of strings
        std::string user_str = "USER_NODE_" + std::to_string(user_dist(gen));
        std::strncpy(tx.user_id, user_str.c_str(), sizeof(tx.user_id) - 1);

        tx.amount = amount_dist(gen);

        // Weighted status allocation
        int stat_val = status_dist(gen);
        std::string status_str = "COMPLETED";
        if (stat_val > 92) {
            status_str = "FAILED";
        } else if (stat_val > 82) {
            status_str = "PENDING";
        }
        std::strncpy(tx.status, status_str.c_str(), sizeof(tx.status) - 1);

        // Output local clear-text info for inspection
        std::cout << std::left 
                  << std::setw(10) << tx.id 
                  << std::setw(20) << tx.user_id 
                  << "$" << std::fixed << std::setprecision(2) << std::setw(14) << tx.amount 
                  << std::setw(15) << tx.status 
                  << tx.timestamp << std::endl;

        // Cast struct into byte buffer
        uint8_t buffer[sizeof(LedgerTransaction)];
        std::memcpy(buffer, &tx, sizeof(LedgerTransaction));

        // Encrypt the buffer in-place
        xor_cipher(buffer, sizeof(LedgerTransaction));

        // Write encrypted chunk & flush instantly to prevent delay
        out_file.write(reinterpret_cast<const char*>(buffer), sizeof(LedgerTransaction));
        out_file.flush();

        // 800 milliseconds interval
        std::this_thread::sleep_for(std::chrono::milliseconds(800));
    }

    out_file.close();
    return 0;
}
