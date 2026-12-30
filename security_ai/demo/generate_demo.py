"""Export feature-only demo CSVs from a model's prepared Test split."""
import argparse
from hashlib import file_digest
import json
from pathlib import Path
from secrets import randbits
from tempfile import TemporaryDirectory

import duckdb


DEMO = Path(__file__).resolve().parent
DEFAULT_TEST = DEMO.parent / "dataset" / "processed" / "CIC_38" / "test.parquet"
LABELS = ("Benign", "DoS", "DDoS")


def identifier(name):
    return '"' + name.replace('"', '""') + '"'


def generate(test, count, seed):
    test = test.resolve()
    manifest = json.loads(test.with_name("manifest.json").read_text(encoding="utf-8"))
    features = manifest["features"]
    mapping = manifest["label_mapping"]
    if set(mapping) != set(LABELS) or manifest["metadata_columns"][:2] != ["label", "y"]:
        raise ValueError("Manifest cần có ba nhãn Benign, DoS, DDoS và hai cột label, y.")
    if count < 1:
        raise ValueError("Số dòng mỗi nhãn phải lớn hơn 0.")
    with test.open("rb") as stream:
        if file_digest(stream, "sha256").hexdigest() != manifest["splits"]["TEST"]["sha256"]:
            raise ValueError("File đầu vào không khớp SHA-256 của tập Test trong manifest.")

    output = DEMO / "output"
    columns = ", ".join(map(identifier, features))
    with duckdb.connect(config={"threads": "2", "memory_limit": "512MB"}) as db:
        db.execute(f"""
            CREATE TEMP TABLE demo_rows AS
            SELECT {columns}, label, y, file_row_number
            FROM read_parquet(?, file_row_number = true)
            QUALIFY row_number() OVER (
                PARTITION BY label ORDER BY hash(file_row_number, ?), file_row_number
            ) <= ?
            """, [str(test), seed, count])
        totals = {(label, code): n for label, code, n in
                  db.execute("SELECT label, y, count(*) FROM demo_rows GROUP BY label, y").fetchall()}
        expected = {(label, mapping[label]): count for label in LABELS}
        if totals != expected:
            raise ValueError("Tập Test thiếu mẫu hoặc mã nhãn không khớp manifest.")

        output.mkdir(exist_ok=True)
        with TemporaryDirectory(dir=output) as temp:
            for label in LABELS:
                rows = db.sql(f"SELECT {columns} FROM demo_rows WHERE label = ? ORDER BY file_row_number",
                              params=[label])
                rows.write_csv(str(Path(temp) / f"{label}.csv"))
            for label in LABELS:
                (Path(temp) / f"{label}.csv").replace(output / f"{label}.csv")
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--test", type=Path, default=DEFAULT_TEST,
                        help="Tập Test Parquet có manifest.json trong cùng thư mục.")
    parser.add_argument("--rows-per-label", type=int, default=1000)
    parser.add_argument("--seed", type=int, help="Dùng lại seed đã in để tạo lại cùng bộ mẫu.")
    args = parser.parse_args()
    seed = randbits(63) if args.seed is None else args.seed
    try:
        output = generate(args.test, args.rows_per_label, seed)
    except (OSError, ValueError, KeyError, duckdb.Error) as error:
        parser.exit(1, f"{error}\n")
    print(f"Seed: {seed}")
    for label in LABELS:
        print(f"{output / (label + '.csv')}  ({args.rows_per_label:,} dòng)")


if __name__ == "__main__":
    main()
