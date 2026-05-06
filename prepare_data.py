import os
import gzip
import sys
import time
import shutil
import gc
import ctypes

# --- CONFIGURATION ---
INPUT_FILE = r"C:\Users\mohil\Downloads\Telegram Desktop\8.15E ICMR.cleaned.csv.gz"
OUTPUT_DIR = r"C:\Users\mohil\Downloads\Telegram Desktop\ICMR_Splits"
CHUNK_SIZE_MB = 2000  # 2GB parts
READ_BUFFER = 1024 * 1024 * 8 # 8MB read buffer

def trim_memory():
    """Force Windows to release cached RAM"""
    gc.collect()
    try:
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.GetCurrentProcess()
        # SET_WORKING_SET_SIZE to -1, -1 clears the working set
        kernel32.SetProcessWorkingSetSize(handle, ctypes.c_size_t(-1), ctypes.c_size_t(-1))
    except:
        pass

def ultra_lean_split():
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    print(f"🛡️  MISSION: Ultra-Lean Manual Split")
    print(f"📦  Input:  {INPUT_FILE}")
    print(f"📂  Output: {OUTPUT_DIR}")
    print()

    target_bytes = CHUNK_SIZE_MB * 1024 * 1024
    total_uncompressed_bytes = 0
    start_time = time.time()
    last_status_time = start_time
    
    try:
        # Use rb mode with NO buffering to avoid Python's internal overhead
        raw_input = open(INPUT_FILE, 'rb', buffering=0)
        gz = gzip.GzipFile(fileobj=raw_input, mode='rb')

        # Get header
        header = gz.readline()
        if not header:
            print("❌ File is empty!")
            return

        part_num = 1
        eof = False
        leftover = b"" # To store the end of a line that gets cut off

        while not eof:
            part_path = os.path.join(OUTPUT_DIR, f"icmr_part_{part_num:04d}.csv")
            current_part_size = 0
            
            with open(part_path, 'wb', buffering=1024*1024) as f_out:
                f_out.write(header)
                current_part_size += len(header)
                
                # If we have leftover from the previous part's last chunk
                if leftover:
                    f_out.write(leftover)
                    current_part_size += len(leftover)
                    leftover = b""

                while current_part_size < target_bytes:
                    chunk = gz.read(READ_BUFFER)
                    if not chunk:
                        eof = True
                        break
                    
                    # If this chunk takes us over the 2GB limit, we need to find the newline
                    if current_part_size + len(chunk) >= target_bytes:
                        last_newline = chunk.rfind(b'\n')
                        if last_newline != -1:
                            # Write up to the newline
                            f_out.write(chunk[:last_newline+1])
                            current_part_size += (last_newline + 1)
                            # Save the rest for the NEXT file
                            leftover = chunk[last_newline+1:]
                            break
                        else:
                            # No newline in this 8MB chunk? Write it and keep looking
                            f_out.write(chunk)
                            current_part_size += len(chunk)
                    else:
                        f_out.write(chunk)
                        current_part_size += len(chunk)

                    # Periodic Status (Time-based to save CPU)
                    now = time.time()
                    if now - last_status_time > 2.0:
                        total_gb = (total_uncompressed_bytes + current_part_size) / (1024**3)
                        elapsed = now - start_time
                        speed = (total_gb * 1024) / elapsed if elapsed > 0 else 0
                        
                        # Get progress from compressed file position
                        comp_pos = raw_input.tell()
                        comp_total = os.path.getsize(INPUT_FILE)
                        eta = (elapsed / comp_pos) * (comp_total - comp_pos) if comp_pos > 0 else 0
                        
                        sys.stdout.write(
                            f"\r🔥 Part {part_num:04d} | {total_gb:.2f} GB | {speed:.1f} MB/s | ETA: {int(eta//60)}m {int(eta%60)}s   "
                        )
                        sys.stdout.flush()
                        last_status_time = now

            total_uncompressed_bytes += current_part_size
            print(f"\n✅ Part {part_num:04d} saved. Trimming RAM...")
            
            # Close file and force RAM cleanup
            trim_memory()
            
            if eof: break
            part_num += 1

        gz.close()
        raw_input.close()
        print(f"\n🏆 MISSION COMPLETE! Total: {total_uncompressed_bytes/(1024**3):.2f} GB")

    except Exception as e:
        print(f"\n❌ Error: {e}")

if __name__ == "__main__":
    ultra_lean_split()
