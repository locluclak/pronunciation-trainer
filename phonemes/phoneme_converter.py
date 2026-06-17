from typing import List
from phonemes.normalizer import TextNormalizer


class CMUDictPhonemeConverter:

    def __init__(self):
        import nltk
        nltk.download('cmudict', quiet=True)
        nltk.download('averaged_perceptron_tagger', quiet=True)
        nltk.download('averaged_perceptron_tagger_eng', quiet=True)
        from nltk.corpus import cmudict
        self._cmudict = cmudict.dict()
        self._g2p = None
        self._normalizer = TextNormalizer()

    def _load_g2p(self):
        if self._g2p is None:
            from g2p_en import G2p
            self._g2p = G2p()

    def _word_to_phonemes(self, word: str) -> List[str]:
        word = self._normalizer.normalize_word(word)
        if not word:
            return []
        if word in self._cmudict:
            return list(self._cmudict[word][0])
        self._load_g2p()
        raw = self._g2p(word)
        return [p for p in raw if p.strip() and p != ' ']

    def convertToPhonem(self, sentence: str) -> List[List[str]]:
        sentence = self._normalizer.normalize(sentence)
        return [self._word_to_phonemes(w) for w in sentence.split() if w]
