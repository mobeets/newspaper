"""Generate the newspaper's daily travel Spanish feature offline."""

import random
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
EPOCH = date(2026, 1, 1)
ESCAPES = {c: '\\' + c for c in '#$%&_{}'}
ESCAPES.update({'\\': r'\textbackslash{}', '~': r'\textasciitilde{}',
                '^': r'\textasciicircum{}'})


def escape(text):
    # Both newspaper templates use UTF-8 and T1 fonts.
    return ''.join(ESCAPES.get(c, c) for c in text)


def entries(filename):
    lines = (HERE / filename).read_text(encoding='utf-8-sig').splitlines()
    items = [line.strip() for line in lines if line.strip() and not line.lstrip().startswith('#')]
    if not items:
        raise ValueError(f'No entries in {filename}')
    return items


def daily_pair(day):
    phrases = entries('spanish_phrases.txt')
    vocab = []
    for row in entries('spanish_vocab.txt'):
        word, _, meaning = row.partition('|')
        if not word.strip() or not meaning.strip():
            raise ValueError(f'Expected Spanish | English in spanish_vocab.txt, got {row!r}')
        vocab.append((word.strip(), meaning.strip()))

    offset = (day - EPOCH).days
    random.Random(666).shuffle(phrases)
    cycle, index = divmod(offset, len(vocab))
    random.Random(667 + cycle).shuffle(vocab)
    return phrases[offset % len(phrases)], vocab[index]


def main(outdir='data', day=None):
    phrase, (word, meaning) = daily_pair(day or date.today())
    output = (r'\textbf{Español} \enspace ' + escape(phrase) + r'\par' + '\n'
              + r'\noindent\emph{' + escape(word) + '} --- ' + escape(meaning) + '\n')
    path = Path(outdir) / 'spanish.tex'
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(output, encoding='utf-8')
    return str(path.resolve())


if __name__ == '__main__':
    print(main())
