"""
Модуль семантического поиска формул по смыслу
"""
import os
from sentence_transformers import SentenceTransformer, util
from data import PHYSICS_DATA

# Отключаем GPU для экономии памяти (используем только CPU)
os.environ['CUDA_VISIBLE_DEVICES'] = ''

# Ленивая загрузка модели
_model = None
_formula_embeddings = None
_formula_items = None
_formula_names = None


def _load_model():
    """Загружает модель при первом использовании"""
    global _model
    if _model is None:
        print("Загрузка модели семантического поиска...")
        # Используем более лёгкую модель для экономии памяти
        _model = SentenceTransformer('paraphrase-multilingual-MiniLM-L12-v2')
        # Принудительно используем CPU
        _model = _model.to('cpu')
        print("Модель загружена!")
    return _model


def _init_formulas():
    """Инициализирует данные формул один раз"""
    global _formula_items, _formula_names, _formula_embeddings
    
    if _formula_items is None:
        # Собираем все названия подразделов (формулы)
        _formula_items = []  # [(section, subsection), ...]
        _formula_names = []  # ["Равномерное движение", ...]
        
        for section, subsections in PHYSICS_DATA.items():
            for subsection in subsections.keys():
                _formula_items.append((section, subsection))
                _formula_names.append(f"{subsection} ({section})")
        
        # Создаем эмбеддинги для всех формул (на CPU, не в тензорах)
        model = _load_model()
        print("Создание эмбеддингов формул...")
        _formula_embeddings = model.encode(_formula_names, convert_to_tensor=False)
        print("Эмбеддинги готовы!")
    
    return _formula_items, _formula_names, _formula_embeddings


def search_formulas(query: str, top_k: int = 5) -> list:
    """
    Семантический поиск формул по запросу
    
    Args:
        query: текст запроса пользователя
        top_k: количество результатов
    
    Returns:
        Список кортежей [(section, subsection, score), ...]
    """
    import numpy as np
    
    # Инициализируем данные при первом вызове
    formula_items, formula_names, formula_embeddings = _init_formulas()
    model = _load_model()
    
    # Кодируем запрос (на CPU, не в тензорах)
    query_embedding = model.encode(query, convert_to_tensor=False)
    
    # Вычисляем косинусное сходство вручную (экономнее памяти)
    query_norm = np.linalg.norm(query_embedding)
    scores = []
    for emb in formula_embeddings:
        emb_norm = np.linalg.norm(emb)
        if emb_norm > 0 and query_norm > 0:
            score = np.dot(query_embedding, emb) / (query_norm * emb_norm)
        else:
            score = 0.0
        scores.append(score)
    
    scores = np.array(scores)
    
    # Получаем top_k лучших результатов
    top_indices = np.argsort(scores)[::-1][:top_k]
    
    results = []
    for idx in top_indices:
        section, subsection = formula_items[idx]
        score = float(scores[idx])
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
