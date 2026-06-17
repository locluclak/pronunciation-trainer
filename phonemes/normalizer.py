import re
from string import punctuation


class TextNormalizer:

    def normalize(self, text: str) -> str:
        text = text.lower()
        text = re.sub(r'\s+', ' ', text)
        words = [self.normalize_word(w) for w in text.split()]
        return ' '.join(w for w in words if w)

    def normalize_word(self, word: str) -> str:
        word = word.lower()
        word = word.strip(punctuation)
        return word
