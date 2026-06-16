from datasets import load_dataset

dataset = load_dataset("parquet", data_files="0000.parquet")

print(dataset["train"]['text'])
#     features: ['file', 'audio', 'text', 'speaker_id', 'chapter_id', 'id'],
#     num_rows: 2620
# })
