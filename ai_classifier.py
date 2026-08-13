import os
import json
import re
import argparse
import torch
from PIL import Image, ImageEnhance, ImageFilter
from transformers import CLIPProcessor, CLIPModel

ITEMS_DIR = os.path.join('assets', 'images', 'items')
CONFIG_DIR = 'config'
OUTPUT_FILE = os.path.join(CONFIG_DIR, 'ai_items_db.json')

MODEL_OPTIONS = {
    'base': 'openai/clip-vit-base-patch32',
    'base16': 'openai/clip-vit-base-patch16',
    'large': 'openai/clip-vit-large-patch14',
}

CHINESE_CATEGORY_MAP = {
    '武器': 'weapon',
    '剑': 'weapon',
    '斧': 'weapon',
    '锤': 'weapon',
    '杖': 'weapon',
    '弓': 'weapon',
    '枪': 'weapon',
    '匕首': 'weapon',
    '剑刃': 'weapon',
    '刃': 'weapon',
    '护甲': 'armor',
    '甲': 'armor',
    '胸甲': 'armor',
    '衣': 'armor',
    '袍': 'armor',
    '服': 'armor',
    '盾': 'shield',
    '盾牌': 'shield',
    '头盔': 'helmet',
    '盔': 'helmet',
    '帽': 'helmet',
    '靴': 'boots',
    '鞋子': 'boots',
    '鞋': 'boots',
    '配饰': 'accessory',
    '饰': 'accessory',
    '戒指': 'accessory',
    '戒': 'accessory',
    '项链': 'accessory',
    '链': 'accessory',
    '护符': 'accessory',
    '吊坠': 'accessory',
    '药水': 'potion',
    '药': 'potion',
    '瓶': 'potion',
    '书': 'book',
    '卷轴': 'book',
    '卷': 'book',
    '食物': 'food',
    '肉': 'food',
    '面包': 'food',
    '粮': 'food',
    '金币': 'gold',
    '钱': 'gold',
    '金': 'gold',
    '材料': 'material',
    '矿石': 'material',
    '石': 'material',
    '碎片': 'material',
    '晶': 'material',
    '皮': 'material',
    '骨': 'material',
    '牙': 'material',
    '鳞': 'material',
    '羽': 'material',
}

WEAPON_SUBTYPE_MAP = {
    '剑': 'sword',
    '刃': 'sword',
    '剑刃': 'sword',
    '短剑': 'dagger',
    '匕首': 'dagger',
    '刀': 'sword',
    '斧': 'axe',
    '战斧': 'axe',
    '锤': 'hammer',
    '战锤': 'hammer',
    '杖': 'staff',
    '法杖': 'staff',
    '权杖': 'staff',
    '弓': 'bow',
    '长弓': 'bow',
}

WEAPON_SUBTYPE_NAMES = {
    'sword': '剑',
    'dagger': '匕首',
    'axe': '斧',
    'hammer': '锤',
    'staff': '法杖',
    'bow': '弓',
    'mace': '权杖',
}

WEAPON_SUBTYPE_PROMPTS = {
    'sword': [
        'pixel art sword long blade',
        'a fantasy sword in pixel style',
        'pixel art longsword katana rapier',
        'sharp sword weapon pixel art',
        'a sword from a fantasy RPG game, pixel art',
        'icon of a sword, pixel style',
        'pixel art medieval sword with ornate hilt',
        'fantasy RPG weapon sword icon pixel art',
        'pixel art double-edged sword gleaming blade',
        'a legendary sword in retro pixel art style',
    ],
    'dagger': [
        'pixel art dagger knife short blade',
        'a small dagger in pixel style',
        'pixel art short sword stiletto',
        'tiny dagger weapon pixel art',
        'a dagger from a fantasy RPG game, pixel art',
        'icon of a dagger, pixel style',
        'pixel art curved dagger with jeweled handle',
        'fantasy RPG weapon dagger icon pixel art',
        'pixel art assassin blade small knife',
        'a swift dagger in retro pixel art style',
    ],
    'axe': [
        'pixel art axe battle axe',
        'a fantasy axe in pixel style',
        'pixel art hatchet greataxe',
        'heavy axe weapon pixel art',
        'an axe from a fantasy RPG game, pixel art',
        'icon of an axe, pixel style',
        'pixel art double-bladed war axe',
        'fantasy RPG weapon axe icon pixel art',
        'pixel art lumberjack axe with wooden handle',
        'a mighty axe in retro pixel art style',
    ],
    'hammer': [
        'pixel art hammer war hammer',
        'a fantasy hammer in pixel style',
        'pixel art mace maul flail',
        'heavy hammer weapon pixel art',
        'a hammer from a fantasy RPG game, pixel art',
        'icon of a hammer, pixel style',
        'pixel art dwarven warhammer with runes',
        'fantasy RPG weapon hammer icon pixel art',
        'pixel art massive two-handed maul',
        'a crushing hammer in retro pixel art style',
    ],
    'staff': [
        'pixel art staff magic wand',
        'a fantasy mage staff in pixel style',
        'pixel art wizard staff scepter',
        'magic staff weapon pixel art',
        'a staff from a fantasy RPG game, pixel art',
        'icon of a magic staff, pixel style',
        'pixel art glowing arcane staff with crystal',
        'fantasy RPG weapon staff icon pixel art',
        'pixel art wooden wizard staff with orb',
        'a mystical staff in retro pixel art style',
    ],
    'bow': [
        'pixel art bow longbow',
        'a fantasy bow in pixel style',
        'pixel art archery bow arrow',
        'ranged bow weapon pixel art',
        'a bow from a fantasy RPG game, pixel art',
        'icon of a bow, pixel style',
        'pixel art elven longbow with golden string',
        'fantasy RPG weapon bow icon pixel art',
        'pixel art recurve bow with quiver',
        'a precise bow in retro pixel art style',
    ],
}

# ============== 饰品子类型分类系统 ==============
ACCESSORY_SUBTYPE_MAP = {
    '戒指': 'ring',
    '指环': 'ring',
    '项链': 'necklace',
    '挂坠': 'necklace',
    '颈链': 'necklace',
    '护符': 'amulet',
    '徽章': 'amulet',
    '符咒': 'amulet',
    '手环': 'bracelet',
    '护腕': 'bracelet',
    '手镯': 'bracelet',
    '腕甲': 'bracelet',
    '吊坠': 'pendant',
    '玉坠': 'pendant',
    '耳环': 'earring',
    '耳坠': 'earring',
    '耳饰': 'earring',
}

ACCESSORY_SUBTYPE_NAMES = {
    'ring': '戒指',
    'necklace': '项链',
    'amulet': '护符',
    'bracelet': '手环',
    'pendant': '吊坠',
    'earring': '耳环',
}

ACCESSORY_SUBTYPE_PROMPTS = {
    'ring': [
        'pixel art ring jewelry finger',
        'a fantasy ring in pixel style',
        'pixel art gold ring band',
        'magic ring accessory pixel art',
        'a ring from a fantasy RPG game, pixel art',
        'icon of a ring, pixel style',
        'pixel art enchanted ring with gemstone',
        'fantasy RPG jewelry ring icon pixel art',
    ],
    'necklace': [
        'pixel art necklace chain jewelry',
        'a fantasy necklace in pixel style',
        'pixel art beaded necklace collar',
        'necklace accessory pixel art',
        'a necklace from a fantasy RPG game, pixel art',
        'icon of a necklace, pixel style',
        'pixel art ornate necklace with pendant charm',
        'fantasy RPG jewelry necklace icon pixel art',
    ],
    'amulet': [
        'pixel art amulet talisman charm',
        'a fantasy amulet in pixel style',
        'pixel art badge emblem medallion',
        'magic amulet accessory pixel art',
        'an amulet from a fantasy RPG game, pixel art',
        'icon of an amulet, pixel style',
        'pixel art glowing magical amulet artifact',
        'fantasy RPG accessory amulet icon pixel art',
    ],
    'bracelet': [
        'pixel art bracelet wristband',
        'a fantasy bracelet in pixel style',
        'pixel art wrist guard armband',
        'bracelet wrist accessory pixel art',
        'a bracelet from a fantasy RPG game, pixel art',
        'icon of a bracelet, pixel style',
        'pixel art enchanted wristband with runes',
        'fantasy RPG accessory bracelet icon pixel art',
    ],
    'pendant': [
        'pixel art pendant gemstone',
        'a fantasy pendant in pixel style',
        'pixel art jade pendant locket',
        'pendant jewel accessory pixel art',
        'a pendant from a fantasy RPG game, pixel art',
        'icon of a pendant, pixel style',
        'pixel art hanging pendant with crystal shard',
        'fantasy RPG accessory pendant icon pixel art',
    ],
    'earring': [
        'pixel art earring ear jewelry',
        'a fantasy earring in pixel style',
        'pixel art ear stud drop earring',
        'earring accessory pixel art',
        'an earring from a fantasy RPG game, pixel art',
        'icon of an earring, pixel style',
        'pixel art dangling earring with pearl',
        'fantasy RPG accessory earring icon pixel art',
    ],
}

# ============== 食物子类型分类系统 ==============
FOOD_SUBTYPE_MAP = {
    '肉': 'meat',
    '肉干': 'meat',
    '烤肉': 'meat',
    '鱼': 'fish',
    '烤鱼': 'fish',
    '鱼干': 'fish',
    '面包': 'bread',
    '面饼': 'bread',
    '馒头': 'bread',
    '干粮': 'bread',
    '水果': 'fruit',
    '苹果': 'fruit',
    '浆果': 'fruit',
    '蘑菇': 'mushroom',
    '菌菇': 'mushroom',
    '灵芝': 'mushroom',
    '汤': 'soup',
    '炖汤': 'soup',
    '饮料': 'drink',
    '美酒': 'drink',
    '果汁': 'drink',
    '清茶': 'drink',
}

FOOD_SUBTYPE_NAMES = {
    'meat': '肉',
    'fish': '鱼',
    'bread': '面包',
    'fruit': '水果',
    'mushroom': '蘑菇',
    'soup': '汤',
    'drink': '饮料',
}

FOOD_SUBTYPE_PROMPTS = {
    'meat': [
        'pixel art meat roast beef',
        'a fantasy cooked meat in pixel style',
        'pixel art ham bacon jerky',
        'meat food pixel art',
        'a piece of roasted meat from an RPG game, pixel art',
        'icon of cooked meat, pixel style',
        'pixel art juicy steak on a bone',
        'fantasy RPG food meat icon pixel art',
    ],
    'fish': [
        'pixel art cooked fish salmon',
        'a fantasy fish in pixel style',
        'pixel art grilled fish seafood',
        'fish food pixel art',
        'a fish from a fantasy RPG game, pixel art',
        'icon of a fish, pixel style',
        'pixel art whole grilled fish with fins',
        'fantasy RPG food fish icon pixel art',
    ],
    'bread': [
        'pixel art bread loaf bun',
        'a fantasy bread in pixel style',
        'pixel art pastry cake muffin',
        'bread food pixel art',
        'a bread from a fantasy RPG game, pixel art',
        'icon of bread, pixel style',
        'pixel art golden wheat bread roll',
        'fantasy RPG food bread icon pixel art',
    ],
    'fruit': [
        'pixel art fruit apple berry',
        'a fantasy fruit in pixel style',
        'pixel art grapes peach orange',
        'fruit food pixel art',
        'a fruit from a fantasy RPG game, pixel art',
        'icon of a fruit, pixel style',
        'pixel art colorful mixed fruits basket',
        'fantasy RPG food fruit icon pixel art',
    ],
    'mushroom': [
        'pixel art mushroom fungus',
        'a fantasy mushroom in pixel style',
        'pixel art red cap mushroom truffle',
        'mushroom food pixel art',
        'a mushroom from a fantasy RPG game, pixel art',
        'icon of a mushroom, pixel style',
        'pixel art magical glowing mushroom cap',
        'fantasy RPG food mushroom icon pixel art',
    ],
    'soup': [
        'pixel art soup bowl stew',
        'a fantasy soup in pixel style',
        'pixel art broth porridge hot pot',
        'soup food pixel art',
        'a soup from a fantasy RPG game, pixel art',
        'icon of a soup bowl, pixel style',
        'pixel art steaming hot soup in wooden bowl',
        'fantasy RPG food soup icon pixel art',
    ],
    'drink': [
        'pixel art drink bottle wine',
        'a fantasy drink in pixel style',
        'pixel art juice tea potion',
        'drink beverage pixel art',
        'a drink from a fantasy RPG game, pixel art',
        'icon of a drink bottle, pixel style',
        'pixel art frothy mug of ale or mead',
        'fantasy RPG food drink icon pixel art',
    ],
}

# ============== 材料子类型分类系统 ==============
MATERIAL_SUBTYPE_MAP = {
    '宝石': 'gem',
    '玉石': 'gem',
    '珍珠': 'gem',
    '水晶': 'gem',
    '灵石': 'gem',
    '魔石': 'gem',
    '矿石': 'ore',
    '铁矿': 'ore',
    '金矿': 'ore',
    '精金': 'ore',
    '秘银': 'ore',
    '锭': 'ore',
    '骨': 'monster_part',
    '骨骸': 'monster_part',
    '利齿': 'monster_part',
    '兽皮': 'monster_part',
    '龙鳞': 'monster_part',
    '兽角': 'monster_part',
    '魔角': 'monster_part',
    '爪': 'monster_part',
    '草药': 'herb',
    '灵草': 'herb',
    '药花': 'herb',
    '根茎': 'herb',
    '灵芝': 'herb',
    '木材': 'wood',
    '硬木': 'wood',
    '灵木': 'wood',
    '藤蔓': 'wood',
    '树枝': 'wood',
    '皮革': 'leather',
    '魔皮': 'leather',
    '龙革': 'leather',
    '符文': 'rune',
    '咒印': 'rune',
    '铭文': 'rune',
    '魔晶': 'rune',
}

MATERIAL_SUBTYPE_NAMES = {
    'gem': '宝石',
    'ore': '矿石',
    'monster_part': '怪兽材料',
    'herb': '草药',
    'wood': '木材',
    'leather': '皮革',
    'rune': '符文',
}

MATERIAL_SUBTYPE_PROMPTS = {
    'gem': [
        'pixel art gem jewel crystal',
        'a fantasy gemstone in pixel style',
        'pixel art diamond ruby sapphire pearl',
        'shiny gem material pixel art',
        'a gem from a fantasy RPG game, pixel art',
        'icon of a gemstone, pixel style',
        'pixel art sparkling precious gem faceted',
        'fantasy RPG material gem icon pixel art',
    ],
    'ore': [
        'pixel art ore metal ingot',
        'a fantasy ore in pixel style',
        'pixel art iron gold mithril bar',
        'raw ore material pixel art',
        'an ore from a fantasy RPG game, pixel art',
        'icon of ore, pixel style',
        'pixel art metallic ore chunk with glitter',
        'fantasy RPG material ore icon pixel art',
    ],
    'monster_part': [
        'pixel art bone skull fang claw',
        'a fantasy monster part in pixel style',
        'pixel art dragon scale horn leather',
        'creature part material pixel art',
        'a monster part from a fantasy RPG game, pixel art',
        'icon of monster parts, pixel style',
        'pixel art sharp fangs and claws trophy',
        'fantasy RPG material monster part icon pixel art',
    ],
    'herb': [
        'pixel art herb plant flower',
        'a fantasy herb in pixel style',
        'pixel art grass leaf root mushroom',
        'herbal material pixel art',
        'an herb from a fantasy RPG game, pixel art',
        'icon of herbs, pixel style',
        'pixel art green medicinal herb bundle',
        'fantasy RPG material herb icon pixel art',
    ],
    'wood': [
        'pixel art wood log branch plank',
        'a fantasy wood in pixel style',
        'pixel art timber lumber stick vine',
        'wood material pixel art',
        'a wood from a fantasy RPG game, pixel art',
        'icon of wood, pixel style',
        'pixel art stacked wooden logs and planks',
        'fantasy RPG material wood icon pixel art',
    ],
    'leather': [
        'pixel art leather hide skin pelt',
        'a fantasy leather in pixel style',
        'pixel art fur pelt cured leather',
        'leather material pixel art',
        'a leather from a fantasy RPG game, pixel art',
        'icon of leather, pixel style',
        'pixel art rolled animal hide leather sheet',
        'fantasy RPG material leather icon pixel art',
    ],
    'rune': [
        'pixel art rune stone symbol',
        'a fantasy rune in pixel style',
        'pixel art magic inscription sigil',
        'rune material pixel art',
        'a rune from a fantasy RPG game, pixel art',
        'icon of a rune, pixel style',
        'pixel art glowing magical rune tablet',
        'fantasy RPG material rune icon pixel art',
    ],
}

NUMBER_RANGE_MAP = {
    (1, 63): ['material', 'gem'],
    (64, 73): ['weapon'],
    (74, 83): ['weapon', 'axe'],
    (84, 94): ['weapon', 'bow'],
    (95, 100): ['weapon', 'staff'],
    (101, 106): ['shield'],
    (107, 114): ['helmet'],
    (115, 124): ['armor'],
    (125, 129): ['accessory', 'amulet'],
    (130, 134): ['accessory', 'ring'],
    (135, 140): ['accessory', 'necklace'],
    (141, 145): ['boots'],
    (146, 160): ['accessory', 'bracelet'],
    (161, 175): ['accessory', 'pendant'],
    (176, 195): ['potion'],
    (196, 205): ['food', 'meat'],
    (206, 210): ['food', 'bread'],
    (211, 230): ['book'],
    (231, 255): ['material', 'gem'],
    (256, 280): ['material', 'ore'],
    (281, 300): ['material', 'monster_part'],
}

CATEGORY_PROMPTS = {
    'weapon': [
        'a pixel art of a handheld weapon sword blade',
        'pixel art sword dagger axe hammer held in hand',
        'fantasy melee weapon long blade pixel style',
        'pixel art bow staff mace weapon held upright',
        'a weapon from a fantasy RPG game, pixel art',
        'icon of a weapon, pixel style',
        'pixel art RPG weapon inventory item',
        'fantasy game weapon icon retro pixel art',
    ],
    'armor': [
        'a pixel art of chest armor body protection',
        'pixel art chest plate body armor torso piece',
        'pixel art robe tunic shirt dress worn on body',
        'fantasy torso armor leather metal pixel art',
        'a body armor from a fantasy RPG game, pixel art',
        'icon of chest armor, pixel style',
        'pixel art RPG armor plate mail vest',
        'fantasy game body armor icon retro pixel art',
    ],
    'shield': [
        'a pixel art of a round defensive shield',
        'pixel art round shield kite shield held in arm',
        'fantasy shield buckler tower shield pixel style',
        'pixel art defensive shield with emblem',
        'a shield from a fantasy RPG game, pixel art',
        'icon of a shield, pixel style',
        'pixel art RPG defensive shield with crest',
        'fantasy game shield icon retro pixel art',
    ],
    'helmet': [
        'a pixel art of a helmet hat for the head',
        'pixel art helmet hood crown worn on head',
        'fantasy head armor knight helmet pixel art',
        'pixel art wizard hat helmet mask face guard',
        'a helmet from a fantasy RPG game, pixel art',
        'icon of a helmet, pixel style',
        'pixel art RPG headgear helm visor',
        'fantasy game helmet icon retro pixel art',
    ],
    'accessory': [
        'a pixel art of a ring necklace jewelry',
        'pixel art ring necklace amulet pendant small trinket',
        'fantasy jewelry accessory small ornament pixel style',
        'pixel art bracelet earring gemstone trinket',
        'an accessory from a fantasy RPG game, pixel art',
        'icon of jewelry accessory, pixel style',
        'pixel art RPG jewelry small trinket charm',
        'fantasy game accessory icon retro pixel art',
    ],
    'boots': [
        'a pixel art of boots shoes for feet',
        'pixel art boots sandals shoes pair of footwear',
        'fantasy footwear boots leather cloth pixel art',
        'pixel art iron boots mage shoes slippers pair',
        'boots from a fantasy RPG game, pixel art',
        'icon of boots, pixel style',
        'pixel art RPG footwear greaves sabatons',
        'fantasy game boots icon retro pixel art',
    ],
    'potion': [
        'a pixel art of a potion bottle with liquid',
        'pixel art potion bottle flask vial glass container',
        'fantasy magic potion colorful liquid pixel style',
        'pixel art health mana potion corked bottle',
        'a potion from a fantasy RPG game, pixel art',
        'icon of a potion bottle, pixel style',
        'pixel art RPG alchemy potion colorful vial',
        'fantasy game potion icon retro pixel art',
    ],
    'book': [
        'a pixel art of a book or scroll paper',
        'pixel art book scroll tome grimoire parchment',
        'fantasy magic book ancient tome pixel art',
        'pixel art spell book scroll rolled paper',
        'a book from a fantasy RPG game, pixel art',
        'icon of a book or scroll, pixel style',
        'pixel art RPG spellbook magical tome',
        'fantasy game book scroll icon retro pixel art',
    ],
    'food': [
        'a pixel art of edible food meat fruit',
        'pixel art food meat bread fruit cooked meal',
        'fantasy food item consumable pixel style',
        'pixel art cooked meal fish cheese bread',
        'a food from a fantasy RPG game, pixel art',
        'icon of food, pixel style',
        'pixel art RPG consumable food ration',
        'fantasy game food icon retro pixel art',
    ],
    'gold': [
        'a pixel art of gold coins money',
        'pixel art gold coin money currency treasure',
        'fantasy treasure gold coin pile pixel art',
        'pixel art stack of shiny gold coins',
        'gold coins from a fantasy RPG game, pixel art',
        'icon of gold coins, pixel style',
        'pixel art RPG currency treasure coins',
        'fantasy game gold icon retro pixel art',
    ],
    'material': [
        'a pixel art of raw material stone crystal',
        'pixel art crafting material ore gem bone leather',
        'fantasy raw material resource pixel style',
        'pixel art wood leather crystal rune ingot',
        'a material from a fantasy RPG game, pixel art',
        'icon of crafting material, pixel style',
        'pixel art RPG crafting resource ingredient',
        'fantasy game material icon retro pixel art',
    ],
}

NEGATIVE_PROMPTS = [
    'background', 'empty', 'blank', 'transparent', 'white background',
    'black background', 'noise', 'glitch', 'corrupted image',
    'pixel art of nothing', 'pixel art placeholder',
]

CONFIDENCE_THRESHOLDS = {
    'high': 0.65,
    'medium': 0.35,
}

USE_IMAGE_AUGMENTATION = True
AUGMENTATION_COUNT = 3

# 温度缩放参数：值越小 softmax 越尖锐，值越大越平滑
TEMPERATURE = 1.0
# 负向提示词抑制权重
NEGATIVE_WEIGHT = 0.3

MODEL_SIZE = 'base'


def extract_category_from_filename(filename):
    name_without_ext = os.path.splitext(filename)[0]
    for chinese, english in CHINESE_CATEGORY_MAP.items():
        if chinese in name_without_ext:
            return english, 'filename'
    match = re.search(r'(\d+)', filename)
    if match:
        num = int(match.group())
        for (start, end), categories in NUMBER_RANGE_MAP.items():
            if start <= num <= end:
                return categories[0], 'number'
    return None, None


def preprocess_image(image):
    img = image.copy()
    # 像素艺术专用缩放：使用 NEAREST 保留硬边缘，避免模糊
    target_size = 224
    if img.size[0] < target_size or img.size[1] < target_size:
        # 小尺寸像素图标用 NEAREST 放大
        ratio = max(target_size / img.size[0], target_size / img.size[1])
        new_size = (int(img.size[0] * ratio), int(img.size[1] * ratio))
        img = img.resize(new_size, Image.NEAREST)
    enhancer = ImageEnhance.Contrast(img)
    img = enhancer.enhance(1.3)
    enhancer = ImageEnhance.Sharpness(img)
    img = enhancer.enhance(1.2)
    return img


def extract_weapon_subtype_from_filename(filename):
    name_without_ext = os.path.splitext(filename)[0]
    for chinese, subtype in sorted(WEAPON_SUBTYPE_MAP.items(), key=lambda x: -len(x[0])):
        if chinese in name_without_ext:
            return subtype, 'filename'
    return None, None


def extract_accessory_subtype_from_filename(filename):
    name_without_ext = os.path.splitext(filename)[0]
    for chinese, subtype in sorted(ACCESSORY_SUBTYPE_MAP.items(), key=lambda x: -len(x[0])):
        if chinese in name_without_ext:
            return subtype, 'filename'
    return None, None


def extract_food_subtype_from_filename(filename):
    name_without_ext = os.path.splitext(filename)[0]
    for chinese, subtype in sorted(FOOD_SUBTYPE_MAP.items(), key=lambda x: -len(x[0])):
        if chinese in name_without_ext:
            return subtype, 'filename'
    return None, None


def extract_material_subtype_from_filename(filename):
    name_without_ext = os.path.splitext(filename)[0]
    for chinese, subtype in sorted(MATERIAL_SUBTYPE_MAP.items(), key=lambda x: -len(x[0])):
        if chinese in name_without_ext:
            return subtype, 'filename'
    return None, None


def classify_subtype_by_prompts(model, processor, image, prompts_dict, temperature=None):
    """通用子类型分类函数：对任意 prompts_dict 做 CLIP 零样本子类型分类。

    先对同一子类型的多个提示词 logits 取均值，再做子类型级 softmax。
    支持负向提示词抑制和温度缩放。
    """
    if temperature is None:
        temperature = TEMPERATURE
    text_prompts = []
    prompt_subtypes = []
    for subtype, prompts in prompts_dict.items():
        for p in prompts:
            text_prompts.append(p)
            prompt_subtypes.append(subtype)

    images = augment_image(image)
    all_logits = []

    for img in images:
        inputs = processor(text=text_prompts, images=img, return_tensors="pt", padding=True)
        with torch.no_grad():
            outputs = model(**inputs)
        logits_per_image = outputs.logits_per_image[0]

        # 负向提示词抑制：减去背景/噪点等无关特征的干扰
        neg_inputs = processor(text=NEGATIVE_PROMPTS, images=img, return_tensors="pt", padding=True)
        with torch.no_grad():
            neg_outputs = model(**neg_inputs)
        neg_logits = neg_outputs.logits_per_image[0].max()  # 最强负向 logit
        # 从每个正向 logit 中减去加权负向 logit
        adjusted_logits = logits_per_image - NEGATIVE_WEIGHT * neg_logits
        all_logits.append(adjusted_logits)

    avg_logits = torch.stack(all_logits).mean(dim=0)

    unique_subtypes = []
    subtype_indices = {}
    for i, st in enumerate(prompt_subtypes):
        if st not in subtype_indices:
            subtype_indices[st] = []
            unique_subtypes.append(st)
        subtype_indices[st].append(i)

    subtype_logits = []
    for st in unique_subtypes:
        indices = subtype_indices[st]
        st_avg = avg_logits[indices].mean()
        subtype_logits.append(st_avg)

    subtype_logits_tensor = torch.stack(subtype_logits)
    # 温度缩放：除以温度参数后再做 softmax
    subtype_probs = (subtype_logits_tensor / temperature).softmax(dim=0)

    final_scores = {}
    for i, st in enumerate(unique_subtypes):
        final_scores[st] = subtype_probs[i].item()

    sorted_subtypes = sorted(final_scores.items(), key=lambda x: x[1], reverse=True)
    return sorted_subtypes


def classify_weapon_subtype(model, processor, image):
    return classify_subtype_by_prompts(model, processor, image, WEAPON_SUBTYPE_PROMPTS)


def classify_accessory_subtype(model, processor, image):
    return classify_subtype_by_prompts(model, processor, image, ACCESSORY_SUBTYPE_PROMPTS)


def classify_food_subtype(model, processor, image):
    return classify_subtype_by_prompts(model, processor, image, FOOD_SUBTYPE_PROMPTS)


def classify_material_subtype(model, processor, image):
    return classify_subtype_by_prompts(model, processor, image, MATERIAL_SUBTYPE_PROMPTS)


# 子类型配置表：每个主类别对应的 (filename 提取器, AI 分类器, 名称映射表, NUMBER_RANGE 主类别名)
SUBTYPE_CONFIG = {
    'weapon': {
        'extract_fn': extract_weapon_subtype_from_filename,
        'classify_fn': classify_weapon_subtype,
        'names_map': WEAPON_SUBTYPE_NAMES,
        'range_category': 'weapon',
        'subtype_key': 'weapon_subtype',
        'name_key': 'weapon_subtype_name',
        'conf_key': 'weapon_subtype_confidence',
        'source_key': 'weapon_subtype_source',
        'top3_key': 'weapon_top3',
    },
    'accessory': {
        'extract_fn': extract_accessory_subtype_from_filename,
        'classify_fn': classify_accessory_subtype,
        'names_map': ACCESSORY_SUBTYPE_NAMES,
        'range_category': 'accessory',
        'subtype_key': 'accessory_subtype',
        'name_key': 'accessory_subtype_name',
        'conf_key': 'accessory_subtype_confidence',
        'source_key': 'accessory_subtype_source',
        'top3_key': 'accessory_top3',
    },
    'food': {
        'extract_fn': extract_food_subtype_from_filename,
        'classify_fn': classify_food_subtype,
        'names_map': FOOD_SUBTYPE_NAMES,
        'range_category': 'food',
        'subtype_key': 'food_subtype',
        'name_key': 'food_subtype_name',
        'conf_key': 'food_subtype_confidence',
        'source_key': 'food_subtype_source',
        'top3_key': 'food_top3',
    },
    'material': {
        'extract_fn': extract_material_subtype_from_filename,
        'classify_fn': classify_material_subtype,
        'names_map': MATERIAL_SUBTYPE_NAMES,
        'range_category': 'material',
        'subtype_key': 'material_subtype',
        'name_key': 'material_subtype_name',
        'conf_key': 'material_subtype_confidence',
        'source_key': 'material_subtype_source',
        'top3_key': 'material_top3',
    },
}


# 子类型提示词字典映射：用于联合分类时快速获取子类型提示词
SUBTYPE_PROMPTS_MAP = {
    'weapon': WEAPON_SUBTYPE_PROMPTS,
    'accessory': ACCESSORY_SUBTYPE_PROMPTS,
    'food': FOOD_SUBTYPE_PROMPTS,
    'material': MATERIAL_SUBTYPE_PROMPTS,
}


def joint_refine_category(sorted_cats, image, model, processor):
    """主-子类型联合分类：当主类别 AI 置信度低时，通过子类型分类结果辅助确认。

    对 top-2 候选主类别分别运行子类型分类，用综合得分重新排序。
    综合得分 = 主类别_conf * 0.4 + 子类型_conf * 0.6
    返回 (refined_category, refined_confidence, refined_sorted_cats)
    """
    # 只取 top-2 且有子类型分类器的主类别
    candidates = []
    for cat, conf in sorted_cats[:3]:
        if cat in SUBTYPE_PROMPTS_MAP:
            candidates.append((cat, conf))
    if len(candidates) < 2:
        return sorted_cats[0][0], sorted_cats[0][1], sorted_cats

    scored = []
    for cat, main_conf in candidates:
        prompts_dict = SUBTYPE_PROMPTS_MAP[cat]
        sub_results = classify_subtype_by_prompts(model, processor, image, prompts_dict)
        best_sub_conf = sub_results[0][1] if sub_results else 0
        # 综合得分
        combined = main_conf * 0.4 + best_sub_conf * 0.6
        scored.append((cat, main_conf, best_sub_conf, combined))

    # 按综合得分排序
    scored.sort(key=lambda x: x[3], reverse=True)
    best_cat, best_main_conf, _, _ = scored[0]

    # 如果联合分类改变了结果，调整置信度
    if best_cat != sorted_cats[0][0]:
        refined_conf = min(best_main_conf * 1.1, 0.7)  # 联合确认后略微提升置信度
    else:
        refined_conf = min(best_main_conf * 1.05, 0.85)  # 确认原结果，略微提升

    return best_cat, refined_conf, sorted_cats


def determine_subtype(category, filename, image, model, processor):
    """对给定主类别做子类型识别（文件名→编号范围→AI 三级回退）。

    改进版：对 filename 和 number 来源赋予不同置信度，AI 覆盖条件更细致。
    返回 (subtype, confidence, source, top3_list)，subtype 为 None 表示无识别结果。
    """
    if category not in SUBTYPE_CONFIG:
        return None, 0, None, []

    cfg = SUBTYPE_CONFIG[category]
    extract_fn = cfg['extract_fn']
    classify_fn = cfg['classify_fn']
    names_map = cfg['names_map']
    range_category = cfg['range_category']

    subtype = None
    subtype_conf = 0
    subtype_source = None
    top3 = []

    # 第一级：文件名识别
    fn_subtype, fn_src = extract_fn(filename)
    if fn_subtype:
        subtype = fn_subtype
        subtype_conf = 0.92  # 文件名来源置信度高
        subtype_source = fn_src
    else:
        # 第二级：编号范围辅助
        match = re.search(r'(\d+)', filename)
        if match:
            num = int(match.group())
            for (start, end), categories in NUMBER_RANGE_MAP.items():
                if start <= num <= end and len(categories) > 1 and categories[0] == range_category:
                    subtype = categories[1]
                    subtype_conf = 0.65  # 编号来源置信度稍低
                    subtype_source = 'number'
                    break

    # 第三级：AI 识别（仅当无结果或置信度不足时调用）
    if not subtype or subtype_conf < 0.80:
        subtype_results = classify_fn(model, processor, image)
        ai_subtype, ai_subtype_conf = subtype_results[0]
        if subtype:
            # 已有 filename/number 来源结果
            # filename 来源（0.92）：AI 需极高置信度才覆盖
            # number 来源（0.65）：AI 中等置信度即可覆盖
            override_threshold = 0.75 if subtype_source == 'filename' else 0.5
            if ai_subtype_conf >= override_threshold and ai_subtype != subtype:
                subtype = ai_subtype
                subtype_conf = ai_subtype_conf
                subtype_source = 'ai'
            elif ai_subtype == subtype:
                # AI 确认了 filename/number 的判断，提升置信度
                subtype_conf = min(max(subtype_conf, ai_subtype_conf), 0.95)
        else:
            subtype = ai_subtype
            subtype_conf = ai_subtype_conf
            subtype_source = 'ai'

        # 保存 top3（仅在调用过 AI 时才有）
        for st, conf in subtype_results[:3]:
            top3.append({
                'subtype': st,
                'name': names_map.get(st, st),
                'confidence': round(conf, 3)
            })

    return subtype, subtype_conf, subtype_source, top3


def augment_image(image):
    augmented = [image.copy()]
    if USE_IMAGE_AUGMENTATION:
        # 亮度增强
        enhancer = ImageEnhance.Brightness(image)
        augmented.append(enhancer.enhance(1.2))
        augmented.append(enhancer.enhance(0.85))
        # 对比度增强
        enhancer = ImageEnhance.Contrast(image)
        augmented.append(enhancer.enhance(1.15))
        augmented.append(enhancer.enhance(0.9))
        # 微小旋转（±5°，像素艺术保持近邻插值）
        rotated_cw = image.rotate(-5, resample=Image.NEAREST, expand=False, fillcolor=(0, 0, 0))
        augmented.append(rotated_cw)
        rotated_ccw = image.rotate(5, resample=Image.NEAREST, expand=False, fillcolor=(0, 0, 0))
        augmented.append(rotated_ccw)
        # 缩放（0.9x / 1.1x）
        w, h = image.size
        smaller = image.resize((int(w * 0.9), int(h * 0.9)), Image.NEAREST)
        canvas = Image.new('RGB', (w, h), (0, 0, 0))
        offset = ((w - smaller.size[0]) // 2, (h - smaller.size[1]) // 2)
        canvas.paste(smaller, offset)
        augmented.append(canvas)
        # 色彩抖动
        enhancer = ImageEnhance.Color(image)
        augmented.append(enhancer.enhance(1.3))
        augmented.append(enhancer.enhance(0.7))
    return augmented[:AUGMENTATION_COUNT + 1]


def classify_image(model, processor, text_prompts, prompt_categories, image, temperature=None):
    if temperature is None:
        temperature = TEMPERATURE
    images = augment_image(image)
    all_logits = []

    for img in images:
        inputs = processor(text=text_prompts, images=img, return_tensors="pt", padding=True)
        with torch.no_grad():
            outputs = model(**inputs)
        logits_per_image = outputs.logits_per_image[0]

        # 负向提示词抑制
        neg_inputs = processor(text=NEGATIVE_PROMPTS, images=img, return_tensors="pt", padding=True)
        with torch.no_grad():
            neg_outputs = model(**neg_inputs)
        neg_logits = neg_outputs.logits_per_image[0].max()
        adjusted_logits = logits_per_image - NEGATIVE_WEIGHT * neg_logits
        all_logits.append(adjusted_logits)

    avg_logits = torch.stack(all_logits).mean(dim=0)

    unique_cats = []
    cat_indices = {}
    for i, cat in enumerate(prompt_categories):
        if cat not in cat_indices:
            cat_indices[cat] = []
            unique_cats.append(cat)
        cat_indices[cat].append(i)

    cat_logits = []
    for cat in unique_cats:
        indices = cat_indices[cat]
        cat_avg = avg_logits[indices].mean()
        cat_logits.append(cat_avg)

    cat_logits_tensor = torch.stack(cat_logits)
    # 温度缩放
    cat_probs = (cat_logits_tensor / temperature).softmax(dim=0)

    final_scores = {}
    for i, cat in enumerate(unique_cats):
        final_scores[cat] = cat_probs[i].item()

    sorted_cats = sorted(final_scores.items(), key=lambda x: x[1], reverse=True)
    return sorted_cats


def get_confidence_level(confidence):
    if confidence >= CONFIDENCE_THRESHOLDS['high']:
        return 'high'
    elif confidence >= CONFIDENCE_THRESHOLDS['medium']:
        return 'medium'
    else:
        return 'low'


def main():
    global MODEL_SIZE, TEMPERATURE, NEGATIVE_WEIGHT, AUGMENTATION_COUNT

    # 修复 Windows 控制台编码问题
    import sys
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
        sys.stderr.reconfigure(encoding='utf-8', errors='replace')

    # 命令行参数解析
    parser = argparse.ArgumentParser(description='AI 物品分类器 - CLIP 零样本识别')
    parser.add_argument('--model-size', choices=list(MODEL_OPTIONS.keys()),
                        default=MODEL_SIZE,
                        help=f'CLIP 模型尺寸 (默认: {MODEL_SIZE})')
    parser.add_argument('--temperature', type=float, default=TEMPERATURE,
                        help=f'温度缩放参数，越小越尖锐 (默认: {TEMPERATURE})')
    parser.add_argument('--negative-weight', type=float, default=NEGATIVE_WEIGHT,
                        help=f'负向提示词抑制权重 (默认: {NEGATIVE_WEIGHT})')
    parser.add_argument('--augment-count', type=int, default=AUGMENTATION_COUNT,
                        help=f'数据增强数量 (默认: {AUGMENTATION_COUNT})')
    args = parser.parse_args()

    MODEL_SIZE = args.model_size
    TEMPERATURE = args.temperature
    NEGATIVE_WEIGHT = args.negative_weight
    AUGMENTATION_COUNT = args.augment_count

    model_id = MODEL_OPTIONS[MODEL_SIZE]
    print(f"正在加载 CLIP 模型 ({model_id})...")
    print(f"温度缩放: {TEMPERATURE}, 负向抑制权重: {NEGATIVE_WEIGHT}, 增强数量: {AUGMENTATION_COUNT}")

    model = CLIPModel.from_pretrained(model_id)
    processor = CLIPProcessor.from_pretrained(model_id)

    text_prompts = []
    prompt_categories = []
    for cat, prompts in CATEGORY_PROMPTS.items():
        for p in prompts:
            text_prompts.append(p)
            prompt_categories.append(cat)

    print(f"提示词总数: {len(text_prompts)}")

    if not os.path.exists(ITEMS_DIR):
        print(f"找不到文件夹: {ITEMS_DIR}")
        return

    result_db = {}
    valid_extensions = ('.bmp', '.png', '.jpg')
    images = [f for f in os.listdir(ITEMS_DIR) if f.lower().endswith(valid_extensions)]

    print(f"找到 {len(images)} 个图标，开始 AI 识别...")

    stats = {'high': 0, 'medium': 0, 'low': 0}
    category_counts = {}
    filename_hits = 0
    number_hits = 0
    ai_hits = 0
    # 各主类别子类型分布统计
    subtype_counts_by_category = {
        'weapon': {},
        'accessory': {},
        'food': {},
        'material': {},
    }

    # 需要进行子类型识别的主类别
    SUBTYPE_CATEGORIES = ('weapon', 'accessory', 'food', 'material')

    for i, filename in enumerate(images):
        img_path = os.path.join(ITEMS_DIR, filename)
        try:
            image = Image.open(img_path).convert("RGB")
            # 像素艺术预处理：NEAREST 缩放保留硬边缘
            image = preprocess_image(image)

            filename_category, source_type = extract_category_from_filename(filename)

            if filename_category and source_type == 'filename':
                best_category = filename_category
                best_confidence = 0.95
                conf_level = 'high'
                filename_hits += 1
                sorted_cats = [(filename_category, 0.95)]
            else:
                sorted_cats = classify_image(model, processor, text_prompts, prompt_categories, image)
                best_category, best_confidence = sorted_cats[0]
                conf_level = get_confidence_level(best_confidence)

            if filename_category and source_type == 'number':
                number_top_match = None
                number_top_conf = 0.0
                for cat, conf in sorted_cats:
                    if cat == filename_category:
                        number_top_match = cat
                        number_top_conf = conf
                        break

                if best_confidence < 0.55:
                    if number_top_match and number_top_conf > 0.15:
                        best_category = number_top_match
                        best_confidence = max(number_top_conf, 0.5)
                        conf_level = 'medium'
                    else:
                        best_category = filename_category
                        best_confidence = max(best_confidence, 0.4)
                        conf_level = 'medium'
                    number_hits += 1
                elif number_top_match and number_top_conf > best_confidence * 0.7 and best_confidence < 0.6:
                    best_category = number_top_match
                    best_confidence = max(number_top_conf, 0.45)
                    conf_level = 'medium'
                    number_hits += 1
                else:
                    ai_hits += 1
            else:
                ai_hits += 1

            # 主-子类型联合分类：当 AI 主类别置信度低时，用子类型结果辅助确认
            if best_confidence < 0.5 and (not source_type or source_type == 'ai'):
                refined_cat, refined_conf, _ = joint_refine_category(
                    sorted_cats, image, model, processor
                )
                if refined_cat != best_category:
                    best_category = refined_cat
                    best_confidence = refined_conf
                    conf_level = get_confidence_level(best_confidence)

            stats[conf_level] += 1

            top3 = []
            for cat, conf in sorted_cats[:3]:
                top3.append({
                    'category': cat,
                    'confidence': round(conf, 3)
                })

            item_data = {
                'ai_category': best_category,
                'confidence': round(best_confidence, 3),
                'confidence_level': conf_level,
                'top3': top3,
                'source': source_type if source_type else 'ai',
            }

            # 子类型识别（weapon / accessory / food 共用同一逻辑）
            subtype_info_str = ''
            if best_category in SUBTYPE_CATEGORIES:
                cfg = SUBTYPE_CONFIG[best_category]
                sub, sub_conf, sub_src, sub_top3 = determine_subtype(
                    best_category, filename, image, model, processor
                )
                if sub:
                    names_map = cfg['names_map']
                    item_data[cfg['subtype_key']] = sub
                    item_data[cfg['name_key']] = names_map.get(sub, sub)
                    item_data[cfg['conf_key']] = round(sub_conf, 3)
                    item_data[cfg['source_key']] = sub_src
                    if sub_top3:
                        item_data[cfg['top3_key']] = sub_top3

                    # 子类型分布统计
                    counter = subtype_counts_by_category[best_category]
                    counter[sub] = counter.get(sub, 0) + 1

                    sub_name = names_map.get(sub, sub)
                    subtype_info_str = f' [{sub_name}]'

            result_db[filename] = item_data

            if best_category not in category_counts:
                category_counts[best_category] = 0
            category_counts[best_category] += 1

            conf_icon = '🟢' if conf_level == 'high' else ('🟡' if conf_level == 'medium' else '🔴')
            source_icon = '📝' if source_type == 'filename' else ('🔢' if source_type == 'number' else '🤖')
            print(f"[{i+1}/{len(images)}] {conf_icon}{source_icon} {filename} -> {best_category}{subtype_info_str} ({best_confidence:.1%})")

        except Exception as e:
            print(f"处理 {filename} 时出错: {e}")
            result_db[filename] = {
                'ai_category': 'unknown',
                'confidence': 0,
                'confidence_level': 'error',
                'error': str(e),
                'top3': [],
                'source': 'error',
            }

    os.makedirs(CONFIG_DIR, exist_ok=True)
    with open(OUTPUT_FILE, 'w', encoding='utf-8') as f:
        json.dump(result_db, f, indent=4, ensure_ascii=False)

    print(f"\n✅ AI 识别完成！结果已保存至 {OUTPUT_FILE}")
    print(f"\n📊 识别统计:")
    print(f"   高置信度 (≥65%): {stats['high']} ({stats['high']/len(images)*100:.1f}%)")
    print(f"   中置信度 (35-65%): {stats['medium']} ({stats['medium']/len(images)*100:.1f}%)")
    print(f"   低置信度 (<35%): {stats['low']} ({stats['low']/len(images)*100:.1f}%)")
    print(f"\n📥 分类来源:")
    print(f"   文件名识别: {filename_hits}")
    print(f"   编号规律辅助: {number_hits}")
    print(f"   AI识别: {ai_hits}")
    print(f"\n📦 类别分布:")
    for cat, count in sorted(category_counts.items(), key=lambda x: -x[1]):
        print(f"   {cat}: {count}")

    SUBTYPE_LABELS = {
        'weapon': '⚔️  武器子类型分布',
        'accessory': '💍 饰品子类型分布',
        'food': '🍖 食物子类型分布',
        'material': '💎 材料子类型分布',
    }
    for cat in SUBTYPE_CATEGORIES:
        counter = subtype_counts_by_category[cat]
        if not counter:
            continue
        names_map = SUBTYPE_CONFIG[cat]['names_map']
        print(f"\n{SUBTYPE_LABELS[cat]}:")
        for st, count in sorted(counter.items(), key=lambda x: -x[1]):
            name = names_map.get(st, st)
            print(f"   {name}({st}): {count}")

    print("\n💡 提示:")
    print("   - 优先使用中文文件名识别，准确率最高")
    print("   - 数字编号文件使用AI识别，低置信度时参考编号范围")
    print("   - 武器子类型 (weapon_subtype): 剑/匕首/斧/锤/法杖/弓")
    print("   - 饰品子类型 (accessory_subtype): 戒指/项链/护符/手环/吊坠/耳环")
    print("   - 食物子类型 (food_subtype): 肉/鱼/面包/水果/蘑菇/汤/饮料")
    print("   - 材料子类型 (material_subtype): 宝石/矿石/怪兽材料/草药/木材/皮革/符文")


if __name__ == "__main__":
    main()
