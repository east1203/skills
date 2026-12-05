import urllib.request, json

codes = [
    '600309','600426','600989','002648',
    '002493','600346','000703','000301','601233',
    '600160','603379','605020',
    '600096','600141','000893','600486',
    '002001','600352',
    '002709','002812','300037','002407',
    '603650','300054','002409','300285','600378',
    '688716','002886',
    '002064',
    '603260','000830',
    '002140',
    '002460','002466',
]

prefixed = []
for c in codes:
    if c.startswith(('6','9')): prefixed.append(f'sh{c}')
    elif c.startswith('8'): prefixed.append(f'bj{c}')
    else: prefixed.append(f'sz{c}')

url = 'https://qt.gtimg.cn/q=' + ','.join(prefixed)
req = urllib.request.Request(url)
req.add_header('User-Agent', 'Mozilla/5.0')
resp = urllib.request.urlopen(req, timeout=15)
data = resp.read().decode('gbk')

result = {}
for line in data.strip().split(';'):
    if not line.strip() or '=' not in line or '"' not in line: continue
    key = line.split('=')[0].split('_')[-1]
    vals = line.split('"')[1].split('~')
    if len(vals) < 53: continue
    code = key[2:]
    result[code] = {
        'name': vals[1],
        'price': float(vals[3]) if vals[3] else 0,
        'change_pct': float(vals[32]) if vals[32] else 0,
        'pe_ttm': float(vals[39]) if vals[39] else 0,
        'pb': float(vals[46]) if vals[46] else 0,
        'mcap': float(vals[45]) if vals[45] else 0,
    }

with open(r'C:\Users\dongyongkang\.claude\skills\industry-insight\quotes_output.json', 'w', encoding='utf-8') as f:
    json.dump(result, f, ensure_ascii=False, indent=2)

print("Done! Saved to quotes_output.json")
print(f"Total companies: {len(result)}")
for code, d in result.items():
    print(f"{code} {d['name']}: price={d['price']}, PE={d['pe_ttm']}, PB={d['pb']}, mcap={d['mcap']}亿")
