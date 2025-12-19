"""
Модуль семантического поиска формул по смыслу
"""
from sentence_transformers import SentenceTransformer, util
from data import PHYSICS_DATA

# Загружаем модель (один раз при импорте)
print("Загрузка модели семантического поиска...")
model = SentenceTransformer('paraphrase-multilingual-MiniLM-L12-v2')
print("Модель загружена!")

# Собираем все названия подразделов (формулы)
formula_items = []  # [(section, subsection), ...]
formula_names = []  # ["Равномерное движение", ...]

for section, subsections in PHYSICS_DATA.items():
    for subsection in subsections.keys():
        formula_items.append((section, subsection))
        formula_names.append(f"{subsection} ({section})")

# Создаем эмбеддинги для всех формул
formula_embeddings = model.encode(formula_names, convert_to_tensor=True)


def search_formulas(query: str, top_k: int = 5) -> list:
    """
    Семантический поиск формул по запросу
    
    Args:
        query: текст запроса пользователя
        top_k: количество результатов
    
    Returns:
        Список кортежей [(section, subsection, score), ...]
    """
    query_embedding = model.encode(query, convert_to_tensor=True)
    scores = util.cos_sim(query_embedding, formula_embeddings)[0]
    
    # Получаем top_k лучших результатов
    top_indices = scores.argsort(descending=True)[:top_k]
    
    results = []
    for idx in top_indices:
        section, subsection = formula_items[idx]
        score = scores[idx].item()
        if score > 0.3:  # Минимальный порог релевантности
            results.append((section, subsection, score))
    
    return results


if __name__ == "__main__":
    # Тест
    test_queries = [
        "как найти скорость",
        "пш буфера",  # с опечаткой
        "формула теплоты",
        "закон ньютона",
        "трение скольжения",
    ]
    
    for q in test_queries:
        print(f"\nЗапрос: '{q}'")
        results = search_formulas(q, top_k=3)
        for section, subsection, score in results:
            print(f"  {score:.2f}: {section} -> {subsection}")
