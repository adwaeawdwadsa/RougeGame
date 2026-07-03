import os
import json
import torch
from PIL import Image, ImageEnhance
from transformers import CLIPProcessor, CLIPModel

ITEMS_DIR = os.path.join('assets', 'images', 'items')
CONFIG_DIR = 'config'
OUTPUT_FILE = os.path.join(CONFIG_DIR, 'ai_items_db.json')

MODEL_OPTIONS = {
    'base': 'openai/clip-vit-base-patch32',
    'base16': 'openai/clip-vit-base-patch16',
    'large': 'openai/clip-vit-large-patch14',
}

CATEGORY_PROMPTS = {
    'weapon': [
        'a pixel art of a sword or weapon',
        'pixel art sword dagger knife blade',
        'pixel art axe hammer mace staff',
        'a fantasy weapon in pixel style',
        'pixel art bow crossbow ranged weapon',
    ],
    'armor': [
        'a pixel art of an armor or clothes',
        'pixel art chest plate body armor',
        'pixel art robe tunic shirt dress',
        'fantasy armor chest piece pixel art',
        'pixel art leather metal armor',
    ],
    'shield': [
        'a pixel art of a shield',
        'pixel art round shield kite shield',
        'fantasy shield buckler pixel style',
        'pixel art defensive shield',
    ],
    'helmet': [
        'a pixel art of a helmet or hat',
        'pixel art helmet hood crown',
        'fantasy head armor pixel art',
        'pixel art wizard hat knight helmet',
    ],
    'accessory': [
        'a pixel art of a ring or necklace',
        'pixel art ring necklace amulet pendant',
        'fantasy jewelry accessory pixel style',
        'pixel art bracelet earring trinket',
    ],
    'boots': [
        'a pixel art of boots or shoes',
        'pixel art boots sandals shoes',
        'fantasy footwear pixel art',
        'pixel art leather boots iron boots',
    ],
    'potion': [
        'a pixel art of a potion bottle',
        'pixel art potion bottle flask vial',
        'fantasy magic potion pixel style',
        'pixel art health mana potion',
        'pixel art colorful liquid bottle',
    ],
    'book': [
        'a pixel art of a book or scroll',
        'pixel art book scroll tome grimoire',
        'fantasy magic book pixel art',
        'pixel art spell book ancient scroll',
    ],
    'food': [
        'a pixel art of food or meat',
        'pixel art food meat bread fruit',
        'fantasy food item pixel style',
        'pixel art cooked meal fish cheese',
    ],
    'gold': [
        'a pixel art of gold coins',
        'pixel art gold coin money currency',
        'fantasy treasure gold pixel art',
        'pixel art pile of coins',
    ],
    'material': [
        'a pixel art of raw material stone or bone',
        'pixel art crafting material ore gem',
        'fantasy raw material pixel style',
        'pixel art wood leather cloth ingot',
        'pixel art herb crystal rune stone',
    ],
}

CONFIDENCE_THRESHOLDS = {
    'high': 0.7,
    'medium': 0.4,
}

USE_IMAGE_AUGMENTATION = False
AUGMENTATION_COUNT = 3

MODEL_SIZE = 'base'


def augment_image(image):
    augmented = [image.copy()]
    if USE_IMAGE_AUGMENTATION:
        enhancer = ImageEnhance.Brightness(image)
        augmented.append(enhancer.enhance(1.2))
        augmented.append(enhancer.enhance(0.8))
        enhancer = ImageEnhance.Contrast(image)
        augmented.append(enhancer.enhance(1.1))
    return augmented[:AUGMENTATION_COUNT + 1]


def classify_image(model, processor, text_prompts, prompt_categories, image):
    images = augment_image(image)
    all_logits = []

    for img in images:
        inputs = processor(text=text_prompts, images=img, return_tensors="pt", padding=True)
        with torch.no_grad():
            outputs = model(**inputs)
        logits_per_image = outputs.logits_per_image
        all_logits.append(logits_per_image)

    avg_logits = torch.stack(all_logits).mean(dim=0)[0]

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
    cat_probs = cat_logits_tensor.softmax(dim=0)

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
    model_id = MODEL_OPTIONS[MODEL_SIZE]
    print(f"正在加载 CLIP 模型 ({model_id})... (首次运行可能需要下载模型文件，请耐心等待)")

    model = CLIPModel.from_pretrained(model_id)
    processor = CLIPProcessor.from_pretrained(model_id)

    text_prompts = []
    prompt_categories = []
    for cat, prompts in CATEGORY_PROMPTS.items():
        for p in prompts:
            text_prompts.append(p)
            prompt_categories.append(cat)

    print(f"提示词总数: {len(text_prompts)} (每个类别 {len(list(CATEGORY_PROMPTS.values())[0])} 个)")

    if not os.path.exists(ITEMS_DIR):
        print(f"找不到文件夹: {ITEMS_DIR}")
        return

    result_db = {}
    valid_extensions = ('.bmp', '.png', '.jpg')
    images = [f for f in os.listdir(ITEMS_DIR) if f.lower().endswith(valid_extensions)]

    print(f"找到 {len(images)} 个图标，开始 AI 识别...")
    if USE_IMAGE_AUGMENTATION:
        print(f"已启用图像增强，每张图测试 {AUGMENTATION_COUNT + 1} 个变体")

    stats = {'high': 0, 'medium': 0, 'low': 0}
    category_counts = {}

    for i, filename in enumerate(images):
        img_path = os.path.join(ITEMS_DIR, filename)
        try:
            image = Image.open(img_path).convert("RGB")

            sorted_cats = classify_image(model, processor, text_prompts, prompt_categories, image)

            best_category, best_confidence = sorted_cats[0]
            conf_level = get_confidence_level(best_confidence)
            stats[conf_level] += 1

            top3 = []
            for cat, conf in sorted_cats[:3]:
                top3.append({
                    'category': cat,
                    'confidence': round(conf, 3)
                })

            result_db[filename] = {
                'ai_category': best_category,
                'confidence': round(best_confidence, 3),
                'confidence_level': conf_level,
                'top3': top3,
            }

            if best_category not in category_counts:
                category_counts[best_category] = 0
            category_counts[best_category] += 1

            conf_icon = '🟢' if conf_level == 'high' else ('🟡' if conf_level == 'medium' else '🔴')
            print(f"[{i+1}/{len(images)}] {conf_icon} {filename} -> {best_category} (置信度: {best_confidence:.1%})")

        except Exception as e:
            print(f"处理 {filename} 时出错: {e}")
            result_db[filename] = {
                'ai_category': 'unknown',
                'confidence': 0,
                'confidence_level': 'error',
                'error': str(e),
                'top3': [],
            }

    os.makedirs(CONFIG_DIR, exist_ok=True)
    with open(OUTPUT_FILE, 'w', encoding='utf-8') as f:
        json.dump(result_db, f, indent=4, ensure_ascii=False)

    print(f"\n✅ AI 识别完成！结果已保存至 {OUTPUT_FILE}")
    print(f"\n📊 识别统计:")
    print(f"   高置信度 (≥70%): {stats['high']} ({stats['high']/len(images)*100:.1f}%)")
    print(f"   中置信度 (40-70%): {stats['medium']} ({stats['medium']/len(images)*100:.1f}%)")
    print(f"   低置信度 (<40%): {stats['low']} ({stats['low']/len(images)*100:.1f}%)")
    print(f"\n📦 类别分布:")
    for cat, count in sorted(category_counts.items(), key=lambda x: -x[1]):
        print(f"   {cat}: {count}")

    print("\n💡 提示:")
    print("   - 每个条目包含 ai_category, confidence, confidence_level, top3 字段")
    print("   - top3 包含前3个最可能的类别及其置信度，方便人工校验")
    print("   - 你现在可以修改 items.py，让它读取这个 JSON 文件来生成道具了。")


if __name__ == "__main__":
    main()
