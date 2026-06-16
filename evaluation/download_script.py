import os
from datasets import load_dataset

# 1. Define your project's local save directory
output_dir = "dataset/librispeech_test_clean"
os.makedirs(output_dir, exist_ok=True)

print("Downloading LibriSpeech 'test.clean' subset...")

# 2. Load only the 'test.clean' split from Hugging Face
# We use trust_remote_code=True as required by the openslr dataset script
dataset = load_dataset("openslr/librispeech_asr", "clean", split="test", trust_remote_code=True)

print(f"Download complete. Saving dataset to {output_dir}...")

# 3. Save the dataset locally to your project folder
dataset.save_to_disk(output_dir)

print(f"Successfully saved to {output_dir}!")