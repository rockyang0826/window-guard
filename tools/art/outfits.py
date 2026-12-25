# 32 位病人的服裝設定與 Gemini 換裝提示詞。原則：台灣冬天晚上隨手套的日常衣服；
# 最外面那件一律全身素色長袖（杯底、加水特寫只能染一個顏色）；服裝種類和有沒有破綻無關；不放商標、文字。
# 用法：py -3.10 tools/art/outfits.py 名稱（boyu、G1、P1…）→ 印出提示詞
import json, pathlib, sys
G = json.loads((pathlib.Path(__file__).parent / 'groups.json').read_text(encoding='utf-8')); PG = G.pop('_ports')
WIND = '{c} thin nylon windbreaker, stand collar, zipper half open, over a plain {i} crew-neck T-shirt'
TRACK = '{c} zip-up track jacket with a short ribbed knit collar, zipped up to the collarbone, a bit of {i} T-shirt at the neck'
HOOD = '{c} zip-up cotton hoodie, hood down behind the neck, two drawstrings, zipper open, over a plain {i} T-shirt'
PULL = '{c} pullover cotton hoodie, hood down behind the neck, two drawstrings'
SHIRT = 'plain solid {c} casual cotton shirt with shirt collar and buttons, worn open like a jacket over a plain {i} T-shirt'
POLO = '{c} long-sleeved polo shirt, soft collar, short three-button placket, worn alone'
CARD = '{c} fine-knit V-neck button cardigan worn open over a plain {i} round-neck top'
DOWN = '{c} light packable down jacket with thin horizontal quilting, low stand collar, zipper half open, over a plain {i} T-shirt'
CREW = '{c} plain smooth cotton crew-neck sweatshirt, no knit texture'
O = {  # 角色: (描述, 年齡, 款式, 主色, 內搭, 年齡修正)
 'boyu': ('man with glasses', 33, SHIRT, 'teal-blue', 'dark charcoal', ''), 'jiahao': ('green lizardman', 33, HOOD, 'orange', 'white', ''),
 'junhong': ('blue-haired cat-ear man', 38, WIND, 'orange', 'dark charcoal', ''), 'shuhao': ('black wolf-ear man', 34, TRACK, 'navy blue', 'white', ''),
 'wenbin': ('grey bearded man', 47, 'plain {c} long-sleeved casual shirt with shirt collar, buttoned up, worn alone', 'olive green', '', 'he must look 47, not 65: salt-and-pepper hair and beard with dark strands, shorter beard, far fewer wrinkles, firm face'),
 'xiaoqing': ('blonde elf woman', 30, CARD, 'teal', 'off-white', ''),
 'yating': ('brown-haired cat-ear woman', 36, TRACK, 'orange', 'white', 'she must look clearly 36, not 20: slightly longer face, smaller eyes, faint smile lines and faint under-eye lines'),
 'yawen': ('woman with round glasses and hair bun', 31, HOOD, 'sage green', 'white', ''),
 'zhihao': ('green orc man', 37, WIND, 'russet brown', 'grey', 'he must look 37, not 50: smoother forehead, no eye bags, fewer wrinkles'),
 'zhiwei': ('green orc man with red mohawk', 39, DOWN, 'navy blue', 'grey', ''), 'zonghan': ('brown-haired wolf-ear man', 32, PULL, 'deep teal-blue', '', ''),
 'daming': ('stocky grey bearded man', 45, POLO, 'denim blue', '', 'he must look 45, not 65: dark hair and beard greying only at the temples, few wrinkles'),
 'jiaming': ('red-skinned horned man', 35, WIND, 'navy blue', 'light grey', ''), 'jianguo': ('grey wolf-ear man', 42, SHIRT, 'olive green', 'white', ''),
 'guanting': ('blond elf man', 29, HOOD, 'forest green', 'white', ''), 'junjie': ('olive-skinned orc man', 36, POLO, 'dark teal', '', ''),
 'mingzhe': ('green lizardman', 40, TRACK, 'brick red', 'white', ''), 'shijie': ('grey-green lizardman', 35, DOWN, 'slate blue', 'white', ''),
 'yongfu': ('brown bearded man', 49, SHIRT, 'coral red', 'cream', ''), 'zhiyuan': ('grey-haired orc man with glasses', 46, SHIRT, 'taupe', 'white', 'he must look 46, not 70: short dark charcoal hair, few wrinkles'),
 'fake': ('red-haired woman with ponytail', 36, DOWN, 'deep red', 'white', ''), 'xinyi': ('pale woman with dark red bun', 30, CARD, 'cream', 'brown', ''),
 'peishan': ('black-haired cat-ear woman', 32, CREW, 'coral pink', '', ''), 'huiru': ('blonde elf woman', 34, CREW, 'taupe beige', '', 'she must look 34, not 20: slightly longer face, smaller eyes, faint smile lines'),
 'yijun': ('brown-haired elf woman with bun', 31, SHIRT, 'rust orange', 'white', ''), 'meihui': ('woman with glasses and long brown hair', 41, DOWN, 'royal blue', 'white', ''),
 'meihua': ('red-skinned horned woman', 43, WIND, 'warm grey', 'dusty rose', ''), 'meiling': ('pale blue woman with teal hair', 33, PULL, 'cream', '', ''),
 'yaqi': ('pale blue woman with pink hair', 28, CREW, 'sage green', '', ''), 'wanting': ('white-haired cat-ear woman', 27, PULL, 'purple', '', ''),
 'xiulan': ('grandmother with grey bun', 61, CARD.replace('a plain {i} round-neck top', 'a small-flower print cream blouse, only the neckline showing'), 'dark red', '', 'she must look 61, not 75: salt-and-pepper hair, softer and fewer wrinkles'),
 'yizhen': ('pale vampire-like woman with long black hair', 29, SHIRT, 'dark plum purple', 'grey', '')}
KEEP = ('Keep layout, framing, head size, poses, hands, cups, liquids, background, species, hair, faces, expressions and the clean anime line style exactly as they are. '
        'Change ONLY the clothing: everyday things ordinary people in Taiwan throw on for a mild winter evening errand, comfortable, plain cut, slightly worn, not fashionable, not a costume. No knitted pullover sweaters any more. '
        'The outer garment is one single solid flat colour everywhere, body and both LONG sleeves alike: no pattern, no stripes, no print, no logo, no text. Same outfit in every cell of the same person. ')
def who(k, age=True):
    d, y, s, c, i, fix = O[k]; return f'{d}, {y}: ' + s.format(c=c, i=i) + ('; ' + fix if fix and age else '') + '.'
def prompt(n):
    if n in PG: ks = PG[n][0]; return ('Edit the FIRST attached image, a 16:9 sprite sheet, 6 equal columns by ' + '3 equal rows on flat pure magenta #FF00FF, one person per row. The SECOND image only shows the new clothes and face of each person: match them exactly. ' + KEEP + ' '.join(f'Row {r + 1}: {who(k)}' for r, k in enumerate(ks)) + ' Background stays flat #FF00FF, no shadows.')
    if n in G: return 'Edit the attached 16:9 sheet, 4 equal columns by 3 equal rows, touching cells, one person per row. ' + KEEP + ' '.join(f'Row {r + 1}: {who(k)}' for r, k in enumerate(G[n]))
    return 'Edit the attached 4:3 sheet, 3x3 equal touching cells, all showing the same person. ' + KEEP + 'The person: ' + who(n)
if __name__ == '__main__':
    for n in sys.argv[1:]: print(f'[{n}]', prompt(n), '\n')
