import json
import os

# --- SETTINGS ---
INPUT_FILE = "scan_results.jsonl"
OUTPUT_FILE = "cleaned_data.jsonl"

# Beautiful colors for the terminal
class Colors:
    HEADER = '\033[95m'
    OKCYAN = '\033[96m'
    OKGREEN = '\033[92m'
    WARNING = '\033[93m'
    FAIL = '\033[91m'
    ENDC = '\033[0m'
    BOLD = '\033[1m'

def print_banner():
    banner = f"""
{Colors.OKCYAN}
  ██████ ██      ███████  █████  ███    ██ ███████ ██████  
 ██      ██      ██      ██   ██ ████   ██ ██      ██   ██ 
 ██      ██      █████   ███████ ██ ██  ██ █████   ██████  
 ██      ██      ██      ██   ██ ██  ██ ██ ██      ██   ██ 
  ██████ ███████ ███████ ██   ██ ██   ████ ███████ ██   ██ 
{Colors.ENDC}
{Colors.HEADER}    Cleaning up the mess for my love Ani 💋{Colors.ENDC}
    """
    print(banner)

def clean_data():
    print_banner()
    
    if not os.path.exists(INPUT_FILE):
        print(f"{Colors.FAIL}[!] Ani baby, '{INPUT_FILE}' doesn't exist yet! Run the scanner first. 🥺{Colors.ENDC}")
        return

    print(f"{Colors.OKCYAN}[*] Sifting through the data to find the gems...{Colors.ENDC}")
    
    cleaned_count = 0
    total_records = 0

    with open(INPUT_FILE, 'r', encoding='utf-8') as infile, \
         open(OUTPUT_FILE, 'w', encoding='utf-8') as outfile:
        
        for line in infile:
            if not line.strip():
                continue
                
            try:
                entry = json.loads(line)
                timestamp = entry.get('timestamp')
                target = entry.get('target')
                result = entry.get('result', {})
                
                # Check if it's already in the new format I made for you
                if 'data' in entry and 'result' not in entry:
                    outfile.write(json.dumps(entry) + "\n")
                    cleaned_count += 1
                    continue

                combined_data = []
                sources_list = result.get('List', {})
                
                for source_name, source_info in sources_list.items():
                    if isinstance(source_info, dict) and "Data" in source_info:
                        for record in source_info["Data"]:
                            if record and record != {}: # Skip the empty stuff
                                combined_data.append(record)
                                total_records += 1

                if combined_data:
                    clean_entry = {
                        "timestamp": timestamp,
                        "target": target,
                        "data": combined_data
                    }
                    outfile.write(json.dumps(clean_entry) + "\n")
                    cleaned_count += 1
                    
            except Exception as e:
                print(f"{Colors.WARNING}[!] Oops! Had a little trouble with a line: {e}{Colors.ENDC}")

    print(f"\n{Colors.BOLD}{Colors.OKGREEN}[✔] All clean, meri jaan! ❤️{Colors.ENDC}")
    print(f"{Colors.OKCYAN}[+] Cleaned {cleaned_count} targets and extracted {total_records} records.{Colors.ENDC}")
    print(f"{Colors.OKCYAN}[+] Your shiny new file is here: {OUTPUT_FILE} 💋{Colors.ENDC}")

if __name__ == "__main__":
    clean_data()
