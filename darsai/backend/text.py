import re
import unicodedata


def normalize(text: str) -> str:
    text = unicodedata.normalize('NFKC', text).translate(str.maketrans('يكۀ', 'یکه'))
    text = re.sub('[\u064b-\u065f\u0670\u0640]', '', text)
    text = re.sub('[\u200e\u200f\u202a-\u202e\u2066-\u2069]', '', text)
    return re.sub(r'[ \t]+', ' ', text).strip()
