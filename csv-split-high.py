import argparse
import os
import time
from typing import BinaryIO, Optional


def _validate_paths(input_file: str, part1: str, part2: str) -> None:
    input_abs = os.path.abspath(input_file)
    part1_abs = os.path.abspath(part1)
    part2_abs = os.path.abspath(part2)

    if input_abs == part1_abs or input_abs == part2_abs:
        raise ValueError("Output paths must be different from input path.")
    if part1_abs == part2_abs:
        raise ValueError("Part 1 and Part 2 output paths must be different.")

    for output_path in (part1_abs, part2_abs):
        parent = os.path.dirname(output_path)
        if parent and not os.path.isdir(parent):
            raise FileNotFoundError(f"Output directory does not exist: {parent}")


class UltraFastMassiveSplitter:
    """
    Fastest practical splitter for very large line-delimited files.

    Strategy:
    - One read pass for writing outputs.
    - Split near byte midpoint but always on a newline boundary.
    - Header copied to both outputs.
    """

    def __init__(
        self,
        input_file: str,
        part1: str,
        part2: str,
        chunk_mb: int = 64,
        newline_scan_mb: int = 8,
    ):
        _validate_paths(input_file, part1, part2)
        self.input_file = input_file
        self.part1 = part1
        self.part2 = part2
        self.file_size = os.path.getsize(input_file)
        self.chunk_size = max(chunk_mb, 4) * 1024 * 1024
        self.newline_scan_size = max(newline_scan_mb, 1) * 1024 * 1024
        self.progress_step_bytes = 10 * 1024**3
        self.write_buffer_size = 4 * 1024 * 1024

    def split_fast_binary(self) -> None:
        print("\n" + "=" * 70)
        print("ULTRA-FAST BINARY SPLIT (safe newline boundary)")
        print("=" * 70)
        print(f"\nInput: {self.input_file}")
        print(f"Size:  {self.file_size / (1024**3):,.2f} GB\n")

        if self.file_size == 0:
            open(self.part1, "wb").close()
            open(self.part2, "wb").close()
            print("Input file is empty. Created two empty output files.\n")
            return

        start = time.perf_counter()

        print("Finding split point...")
        with open(self.input_file, "rb") as f:
            header = f.readline()
            header_size = len(header)

            if header_size >= self.file_size:
                split_byte = header_size
            else:
                data_size = self.file_size - header_size
                target_byte = header_size + (data_size // 2)
                split_byte = self._find_split_byte(f, target_byte, header_size)

            print(f"   Header size: {header_size:,} bytes")
            print(f"   Split at:    {split_byte / (1024**3):.4f} GB")

        print("\nWriting parts...")
        with open(self.input_file, "rb", buffering=0) as infile:
            with open(self.part1, "wb", buffering=self.write_buffer_size) as out1, open(
                self.part2, "wb", buffering=self.write_buffer_size
            ) as out2:
                out1.write(header)
                out2.write(header)

                infile.seek(header_size)
                part1_limit = max(split_byte - header_size, 0)

                part1_data, bytes_done = self._copy_bytes(
                    infile=infile,
                    outfile=out1,
                    limit=part1_limit,
                    bytes_done=header_size,
                    phase="Part 1",
                    start_time=start,
                )

                print(
                    f"   Part 1: 100.0% ({(header_size + part1_data) / (1024**3):,.2f} GB)   "
                )

                part2_data, _ = self._copy_bytes(
                    infile=infile,
                    outfile=out2,
                    limit=None,
                    bytes_done=bytes_done,
                    phase="Part 2",
                    start_time=start,
                )

                print(
                    f"   Part 2: 100.0% ({(header_size + part2_data) / (1024**3):,.2f} GB)   "
                )

        elapsed = time.perf_counter() - start
        written_sizes = [header_size + part1_data, header_size + part2_data]
        self._print_stats(
            elapsed=elapsed,
            written_sizes=written_sizes,
            part1_data=part1_data,
            part2_data=part2_data,
            header_size=header_size,
        )

    def _find_split_byte(self, f: BinaryIO, target_byte: int, header_size: int) -> int:
        target_byte = max(header_size, min(target_byte, self.file_size))
        forward = self._scan_forward_for_newline(f, start=target_byte)
        if forward is not None:
            return forward

        backward = self._scan_backward_for_newline(
            f,
            start=target_byte,
            min_pos=header_size,
        )
        if backward is not None:
            return backward

        return self.file_size

    def _scan_forward_for_newline(self, f: BinaryIO, start: int) -> Optional[int]:
        f.seek(start)
        position = start

        while position < self.file_size:
            read_size = min(self.newline_scan_size, self.file_size - position)
            chunk = f.read(read_size)
            if not chunk:
                return None

            idx = chunk.find(b"\n")
            if idx != -1:
                return position + idx + 1
            position += len(chunk)

        return None

    def _scan_backward_for_newline(
        self, f: BinaryIO, start: int, min_pos: int
    ) -> Optional[int]:
        position = start
        while position > min_pos:
            read_size = min(self.newline_scan_size, position - min_pos)
            position -= read_size
            f.seek(position)
            chunk = f.read(read_size)

            idx = chunk.rfind(b"\n")
            if idx != -1:
                return position + idx + 1

        return None

    def _copy_bytes(
        self,
        infile: BinaryIO,
        outfile: BinaryIO,
        limit: Optional[int],
        bytes_done: int,
        phase: str,
        start_time: float,
    ) -> tuple[int, int]:
        copied = 0
        last_report = bytes_done
        buffer = bytearray(self.chunk_size)
        view = memoryview(buffer)

        while True:
            if limit is None:
                to_read = self.chunk_size
            else:
                remaining = limit - copied
                if remaining <= 0:
                    break
                to_read = min(self.chunk_size, remaining)

            read_bytes = infile.readinto(view[:to_read])
            if read_bytes == 0:
                break

            outfile.write(view[:read_bytes])
            copied += read_bytes
            bytes_done += read_bytes

            if bytes_done - last_report >= self.progress_step_bytes:
                pct = (bytes_done / self.file_size) * 100
                elapsed = time.perf_counter() - start_time
                speed = (bytes_done / (1024**2)) / elapsed if elapsed > 0 else 0
                print(f"   {phase}: {pct:5.1f}% | {speed:,.0f} MB/s", end="\r")
                last_report = bytes_done

        if limit is not None and copied != limit:
            raise IOError(
                f"Unexpected EOF while writing {phase}. "
                f"Expected {limit} bytes, wrote {copied} bytes."
            )

        return copied, bytes_done

    def _print_stats(
        self,
        elapsed: float,
        written_sizes: list[int],
        part1_data: int,
        part2_data: int,
        header_size: int,
    ) -> None:
        total_mb = self.file_size / (1024**2)
        speed = total_mb / elapsed if elapsed > 0 else 0

        expected_output = self.file_size + header_size
        actual_output = os.path.getsize(self.part1) + os.path.getsize(self.part2)
        data_match = (part1_data + part2_data) == (self.file_size - header_size)
        size_match = expected_output == actual_output
        status = "PERFECT" if data_match and size_match else "MISMATCH - CHECK OUTPUT"

        print("\n" + "=" * 70)
        print("SPLIT COMPLETE!")
        print("=" * 70)

        print("\nPerformance:")
        print(f"   Total time:  {elapsed:.1f} seconds ({elapsed / 60:.1f} minutes)")
        print(f"   Speed:       {speed:,.0f} MB/s")
        print(f"   Input size:  {self.file_size / (1024**3):,.2f} GB")

        print("\nOutput Files:")
        print(f"   Part 1: {self.part1}  ({written_sizes[0] / (1024**3):,.2f} GB)")
        print(f"   Part 2: {self.part2}  ({written_sizes[1] / (1024**3):,.2f} GB)")

        print("\nVerification:")
        print(f"   Input data bytes:   {(self.file_size - header_size):,}")
        print(f"   Output data bytes:  {(part1_data + part2_data):,}")
        print(f"   Expected out bytes: {expected_output:,}")
        print(f"   Actual out bytes:   {actual_output:,}")
        print(f"   Status:             {status}")

        print("\n" + "=" * 70 + "\n")


class BalancedApproach:
    """
    Two-pass approach:
    - Pass 1 counts logical lines.
    - Pass 2 splits by row count with low-copy chunk processing.
    """

    def __init__(self, input_file: str, part1: str, part2: str, chunk_mb: int = 64):
        _validate_paths(input_file, part1, part2)
        self.input_file = input_file
        self.part1 = part1
        self.part2 = part2
        self.file_size = os.path.getsize(input_file)
        self.chunk_size = max(chunk_mb, 4) * 1024 * 1024

    def split(self) -> None:
        print("\n" + "=" * 70)
        print("BALANCED APPROACH")
        print("=" * 70)
        print(f"\nFile: {self.input_file}")
        print(f"Size: {self.file_size / (1024**3):,.2f} GB\n")

        total_start = time.perf_counter()

        print("PASS 1: Counting lines...")
        pass1_start = time.perf_counter()
        total_lines = self._count_lines_fast()
        pass1_time = time.perf_counter() - pass1_start
        print(f"   Found {total_lines:,} total lines in {pass1_time:.1f}s\n")

        print("PASS 2: Splitting by row...")
        self._split_by_rows(total_lines)

        total_time = time.perf_counter() - total_start
        speed = (self.file_size / (1024**2)) / total_time if total_time > 0 else 0

        print(f"\nTotal Time: {total_time:.1f}s ({total_time / 60:.1f} min)")
        print(f"Speed:      {speed:,.0f} MB/s")
        print("=" * 70 + "\n")

    def _count_lines_fast(self) -> int:
        newline_count = 0
        last_report = 0
        last_byte = b""

        with open(self.input_file, "rb") as f:
            while True:
                chunk = f.read(self.chunk_size)
                if not chunk:
                    break

                newline_count += chunk.count(b"\n")
                last_byte = chunk[-1:]

                pos = f.tell()
                if pos - last_report > 10 * 1024**3:
                    pct = (pos / self.file_size) * 100 if self.file_size else 100
                    print(f"   {pct:5.1f}%", end="\r")
                    last_report = pos

        print("   100.0%   ")

        if self.file_size == 0:
            return 0
        if newline_count == 0:
            return 1

        return newline_count if last_byte == b"\n" else newline_count + 1

    def _split_by_rows(self, total_lines: int) -> None:
        data_rows = max(total_lines - 1, 0)
        target = data_rows // 2
        lines_written = [0, 0]
        bytes_written = [0, 0]
        line_num = 0
        last_report = 0
        remainder = bytearray()

        with open(self.input_file, "rb", buffering=0) as infile:
            header = infile.readline()

            with open(self.part1, "wb", buffering=4 * 1024 * 1024) as out1, open(
                self.part2, "wb", buffering=4 * 1024 * 1024
            ) as out2:
                out1.write(header)
                out2.write(header)
                bytes_written[0] += len(header)
                bytes_written[1] += len(header)

                while True:
                    chunk = infile.read(self.chunk_size)
                    if not chunk:
                        if remainder:
                            if line_num < target:
                                out1.write(remainder)
                                lines_written[0] += 1
                                bytes_written[0] += len(remainder)
                            else:
                                out2.write(remainder)
                                lines_written[1] += 1
                                bytes_written[1] += len(remainder)
                        break

                    chunk_start = 0

                    if remainder:
                        first_newline = chunk.find(b"\n")
                        if first_newline == -1:
                            remainder.extend(chunk)
                            continue

                        first_line = bytes(remainder) + chunk[: first_newline + 1]
                        remainder.clear()

                        if line_num < target:
                            out1.write(first_line)
                            lines_written[0] += 1
                            bytes_written[0] += len(first_line)
                        else:
                            out2.write(first_line)
                            lines_written[1] += 1
                            bytes_written[1] += len(first_line)
                        line_num += 1
                        chunk_start = first_newline + 1

                    last_newline = chunk.rfind(b"\n", chunk_start)
                    if last_newline == -1:
                        remainder.extend(chunk[chunk_start:])
                        continue

                    newline_count = chunk.count(b"\n", chunk_start, last_newline + 1)
                    chunk_view = memoryview(chunk)

                    if line_num + newline_count <= target:
                        block = chunk_view[chunk_start : last_newline + 1]
                        out1.write(block)
                        bytes_written[0] += len(block)
                        lines_written[0] += newline_count
                        line_num += newline_count
                    elif line_num >= target:
                        block = chunk_view[chunk_start : last_newline + 1]
                        out2.write(block)
                        bytes_written[1] += len(block)
                        lines_written[1] += newline_count
                        line_num += newline_count
                    else:
                        lines_for_part1 = target - line_num
                        offset = chunk_start
                        for _ in range(lines_for_part1):
                            nl = chunk.find(b"\n", offset, last_newline + 1)
                            offset = nl + 1

                        part1_block = chunk_view[chunk_start:offset]
                        part2_block = chunk_view[offset : last_newline + 1]

                        out1.write(part1_block)
                        bytes_written[0] += len(part1_block)
                        lines_written[0] += lines_for_part1

                        out2.write(part2_block)
                        bytes_written[1] += len(part2_block)
                        lines_written[1] += newline_count - lines_for_part1
                        line_num += newline_count

                    remainder.clear()
                    remainder.extend(chunk[last_newline + 1 :])

                    if line_num - last_report > 5_000_000:
                        pct = (line_num / data_rows) * 100 if data_rows > 0 else 100
                        print(f"   {pct:5.1f}%", end="\r")
                        last_report = line_num

        print(f"   Part 1: {lines_written[0]:,} rows ({bytes_written[0] / (1024**3):,.2f} GB)")
        print(f"   Part 2: {lines_written[1]:,} rows ({bytes_written[1] / (1024**3):,.2f} GB)")
        total_rows = lines_written[0] + lines_written[1]
        print(f"   Total:  {total_rows:,} data rows (expected {data_rows:,})")
        if total_rows != data_rows:
            print("   WARNING: Row count mismatch!")


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Split a huge line-delimited CSV into two files with shared header."
    )
    parser.add_argument(
        "input_file",
        nargs="?",
        default="main.csv",
        help="Input CSV path (default: main.csv).",
    )
    parser.add_argument(
        "--part1",
        default="main_part1.csv",
        help="Output path for first split file.",
    )
    parser.add_argument(
        "--part2",
        default="main_part2.csv",
        help="Output path for second split file.",
    )
    parser.add_argument(
        "--mode",
        choices=("fast", "balanced"),
        default="fast",
        help="fast: fastest by byte midpoint + newline boundary, balanced: two-pass row split.",
    )
    parser.add_argument(
        "--chunk-mb",
        type=int,
        default=64,
        help="Chunk size in MB (default: 64).",
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = _parse_args()

    if args.mode == "fast":
        splitter = UltraFastMassiveSplitter(
            input_file=args.input_file,
            part1=args.part1,
            part2=args.part2,
            chunk_mb=args.chunk_mb,
        )
        splitter.split_fast_binary()
    else:
        splitter = BalancedApproach(
            input_file=args.input_file,
            part1=args.part1,
            part2=args.part2,
            chunk_mb=args.chunk_mb,
        )
        splitter.split()
