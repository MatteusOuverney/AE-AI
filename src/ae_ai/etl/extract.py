from pathlib import Path

import pandas as pd


# Declaração de Classes:
class CSVExtractor:
    def __init__(self, file_path):
        self.file_path = Path(file_path)

    def read(self):
        if not self.file_path.is_file():
            raise FileNotFoundError(self.file_path)

        return pd.read_csv(self.file_path, sep=",", encoding="utf-8-sig")

    # Bloco principal


if __name__ == "__main__":
    ROOT_DIR = Path(__file__).resolve().parents[3]

    CSV_Path = ROOT_DIR / "data" / "raw" / "edumetrics_notas_simuladas.csv"

    extractor = CSVExtractor(CSV_Path)

    df = extractor.read()

    print(df.head())
    print(df.shape)
