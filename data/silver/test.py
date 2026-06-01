

# from pathlib import Path

# f = Path("data/gold/outlet_features.parquet")

# print("Exists:", f.exists())
# print("Size:", f.stat().st_size, "bytes")

# import pandas as pd

# df = pd.read_parquet("data/gold/final_model_input.parquet")

# print(df.shape)
# print(df.columns.tolist())

# import pandas as pd

# df = pd.read_parquet("data/silver/outlets_clean.parquet")

# print(df.shape)
# print(df.columns.tolist())

# import pandas as pd

# df = pd.read_parquet("data/bronze/coordinates.parquet")

# print(df.shape)
# print(df.columns.tolist())

# import pandas as pd

# coords = pd.read_parquet("data/bronze/coordinates.parquet")

# western = coords[
#     (coords["Latitude"] >= 6.00) &
#     (coords["Latitude"] <= 7.20) &
#     (coords["Longitude"] >= 79.80) &
#     (coords["Longitude"] <= 80.15)
# ]

# print("Western outlets:", len(western))

import pandas as pd

pred = pd.read_csv("outputs/teamname_predictions.csv")

print(pred["Maximum_Monthly_Liters"].describe())

print("\nNegative predictions:")
print((pred["Maximum_Monthly_Liters"] < 0).sum())