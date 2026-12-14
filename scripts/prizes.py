"""照合済みの回だけに1口あたりの当せん金を紐付ける。"""
import json
import re


def parse_prizes(block):
    prices = {}
    for key, name in [('st', 'ストレート'), ('bx', 'ボックス')]:
        match = re.search(
            rf'<th[^>]*>\s*{name}\s*</th>\s*<td[^>]*>[^<]*</td>\s*'
            r'<td[^>]*>\s*([0-9]+(?:,[0-9]{3})*)円\s*</td>', block)
        if match and (amount := int(match[1].replace(',', ''))) > 0:
            prices[key] = amount
    return prices


def save_prizes(directory, records):
    path = directory / 'prizes.json'
    existing = json.loads(path.read_text(encoding='utf8')) if path.exists() else {}
    for draw, prices in records:
        if not prices:
            continue
        key = str(draw['r'])
        entry = existing.setdefault(key, {'n': draw['n'], 'd': draw['d']})
        if (entry['n'], entry['d']) != (draw['n'], draw['d']):
            raise ValueError(f'当せん金の回号不一致 {key}')
        entry.update(prices)
    if existing:
        rows = [f'"{k}":' + json.dumps(existing[k], separators=(',', ':'))
                for k in sorted(existing, key=int)]
        path.write_text('{\n' + ',\n'.join(rows) + '\n}\n', encoding='utf8')
