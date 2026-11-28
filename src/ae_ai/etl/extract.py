from pathlib import Path

import pandas as pd


# Declaração de Classes:
class CSVExtractor:
    def __init__(self, file_path):
        self.file_path = Path(file_path)

    def read(self, *, as_text: bool = False):
        """Lê o CSV, opcionalmente preservando o texto original de cada campo."""
        if not self.file_path.is_file():
            raise FileNotFoundError(self.file_path)

        frame = pd.read_csv(
            self.file_path,
            sep=",",
            encoding="utf-8-sig",
            dtype=str if as_text else None,
            keep_default_na=not as_text,
            skip_blank_lines=not as_text,
        )
        if as_text and not isinstance(frame.index, pd.RangeIndex):
            raise pd.errors.ParserError("O CSV contém uma linha com mais campos do que o cabeçalho.")
        return frame

    # Bloco principal


if __name__ == "__main__":
    ROOT_DIR = Path(__file__).resolve().parents[3]

    CSV_Path = ROOT_DIR / "data" / "raw" / "edumetrics_notas_simuladas.csv"

    extractor = CSVExtractor(CSV_Path)

    df = extractor.read()

    print(df.head())
    print(df.shape)
