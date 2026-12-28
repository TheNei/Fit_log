import re
MEAL = re.compile(r'早餐|早饭|早上|午饭|午餐|中午|下午|晚上|晚饭|晚餐|夜宵|宵夜|加餐')
GROUP = re.compile(r'[（(]([^()（）]+)[）)]\s*的?\s*([一二三四五六七八九十1-9]|10)成')
NUMBER = r'\d+(?:\.\d+)?'
CN = '零一二三四五六七八九十'


def foods(text, share=1):
    for part in re.split(r'[+，,、。；]', text):
        part = re.sub(r'^(早餐|午饭|晚饭|中午|晚上|午餐|晚餐|回来|吃了?|下午|夜宵|饭后|一根|一瓶|\s)+', '', part)
        part = re.sub(r'^(?:早上|下班后|晚上补充了|补充了|吃火锅：|饭后|大约|大概|一颗|1颗|一根|练前|下班前|补充|吃了|吃|约|再吃|\s)+','',part)
        part = re.sub(r'(?<=g)(左右|的|约)(?=[\u4e00-\u9fff])','',part)
        part = re.sub(r'(?<=g)[。 ]+$','',part)
        m = re.fullmatch(rf'([\u4e00-\u9fff]*?)\s*({NUMBER})\s*(kg|ml|g|l|克|毫升)\s*([\u4e00-\u9fff]*)', part.strip(), re.I)
        if not m:
            continue
        a, n, u, b = m.groups()
        if bool(a) == bool(b) or len(a+b)>10:
            continue
        amount = float(n)*(1000 if u.lower() in ('kg','l') else 1)
        yield dict(name=a+b, amount=amount, unit='ml' if u.lower() in ('ml','l','毫升') else 'g',
                   consumed=round(amount*share, 3))


def extract(text):
    # Normalize nested notes without treating inner weights as extra ingredients.
    text = text.replace('(', '（').replace(')', '）')
    text = re.sub(r'([0-9.]+g[^+，。（）]{1,8})（吃了一半）',r'（\1）五成',text)
    text = re.sub(r'（([^（）]*)（[^（）]*）([^（）]*)）', r'（\1\2）', text)
    text = re.sub(r'的一半(（[^（）]+）)',r'\1五成',text)
    text = re.sub(r'）\s*(?:的|吃了)?(?:一半|半份)', '）五成', text)
    text = re.sub(r'）\s*吃了(?=[一二三四五六七八九1-9]成)', '）', text)
    text = re.sub(r'(花生油|油)炒(?=）)',r'\1',text)
    text = re.sub(r'煎鸡胸肉（(\d+g油)）(\d+g)',r'煎鸡胸肉\2+\1',text)
    text = re.sub(r'（(?:使用|加)(\d+g花生油)煎的?）',r'+\1',text)
    items, dishes, pos = [], [], 0
    for m in GROUP.finditer(text):
        before = text[pos:m.start()]
        name = re.search(r'[\u4e00-\u9fff]+$', before.strip())
        items.extend(foods(re.sub(r'（[^（）]*）','；',before[:before.rfind(name[0])] if name else before)))
        ratio = (int(m[2]) if m[2].isdigit() else CN.index(m[2]))/10
        ingredients = list(foods(m[1], ratio))
        dishes.append(dict(dish=name[0] if name else '', recipe=m[1], share=ratio, ingredients=ingredients))
        pos = m.end()
    # Explicit noodle weights inside a single bowl. Do not add the total sauce as well.
    for bowl in re.findall(r'（([^（）]*熟面[^（）]*)）(?!\s*(?:的|吃了)?[一二三四五六七八九0-9]成)',text[pos:]):
        for match in re.finditer(r'(熟面条?|芝麻酱|麻酱)\s*\d+(?:\.\d+)?g|\d+(?:\.\d+)?g\s*(?:熟面条?|芝麻酱|麻酱)',bowl):
            items.extend(foods(match[0]))
    # Unresolved parentheses may describe an entire batch. Skip their contents.
    items.extend(foods(re.sub(r'（[^（）]*）','；',text[pos:])))
    return items, dishes


