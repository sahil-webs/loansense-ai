"""Load the public credit card dataset.

"Default of Credit Card Clients", I-Cheng Yeh, UCI Machine Learning Repository, CC BY 4.0.
30,000 credit card customers of a bank in Taiwan in 2005. Amounts are in Taiwan dollars.
https://doi.org/10.24432/C55S3H
"""
import io
import urllib.request
import zipfile
from pathlib import Path

import pandas as pd

URL = "https://archive.ics.uci.edu/static/public/350/default+of+credit+card+clients.zip"
FILE = Path("storage/datasets/credit_card_clients.csv")
TARGET = "default"

# Never given to the model. Used only to check whether it treats groups differently.
PERSONAL = ["sex", "age", "education", "marriage"]


def load() -> pd.DataFrame:
    if not FILE.exists():
        FILE.parent.mkdir(parents=True, exist_ok=True)
        print("Downloading the dataset...")
        with urllib.request.urlopen(URL, timeout=60) as response:
            files = zipfile.ZipFile(io.BytesIO(response.read()))
        sheet = pd.read_excel(files.open(files.namelist()[0]), header=1)
        sheet.columns = [name.lower().replace(" ", "_") for name in sheet.columns]
        # The file calls the newest month PAY_0 but the others PAY_2 to PAY_6.
        sheet = sheet.rename(columns={"pay_0": "pay_1", "default_payment_next_month": TARGET})
        sheet.to_csv(FILE, index=False)
    return pd.read_csv(FILE)
