import html
import json
import uuid

import streamlit as st
from datetime import date, datetime
from agro_live_scanner import render_live_scanner


def render_agrobridge(gemini_generate, student=None, query_all=None, execute=None):

    try:
        agro_language = student["language"] if student is not None else "English"
    except (KeyError, IndexError, TypeError):
        agro_language = "English"

    AGRO_HINDI = {
        "SMART AGRICULTURE": "\u0938\u094d\u092e\u093e\u0930\u094d\u091f \u0915\u0943\u0937\u093f",
        "PLANT HEALTH": "\u092a\u094c\u0927\u094b\u0902 \u0915\u093e \u0938\u094d\u0935\u093e\u0938\u094d\u0925\u094d\u092f",
        "Plant health assessment": "\u092a\u094c\u0927\u094b\u0902 \u0915\u0947 \u0938\u094d\u0935\u093e\u0938\u094d\u0925\u094d\u092f \u0915\u093e \u0906\u0915\u0932\u0928",
        "Start with a clear leaf photograph, then add crop and symptom details.": "\u092a\u0924\u094d\u0924\u0940 \u0915\u0940 \u0938\u093e\u092b\u093c \u0924\u0938\u094d\u0935\u0940\u0930 \u0938\u0947 \u0936\u0941\u0930\u0942 \u0915\u0930\u0947\u0902, \u092b\u093f\u0930 \u092b\u0938\u0932 \u0914\u0930 \u0932\u0915\u094d\u0937\u0923\u094b\u0902 \u0915\u0940 \u091c\u093e\u0928\u0915\u093e\u0930\u0940 \u0926\u0947\u0902\u0964",
        "01 " + chr(183) + " Leaf photograph": "01 " + chr(183) + " \u092a\u0924\u094d\u0924\u0940 \u0915\u0940 \u0924\u0938\u094d\u0935\u0940\u0930",
        "Add a clear photograph of the affected plant leaf.": "\u092a\u094d\u0930\u092d\u093e\u0935\u093f\u0924 \u092a\u094c\u0927\u0947 \u0915\u0940 \u092a\u0924\u094d\u0924\u0940 \u0915\u0940 \u0938\u093e\u092b\u093c \u0924\u0938\u094d\u0935\u0940\u0930 \u091c\u094b\u0921\u093c\u0947\u0902\u0964",
        "Choose how to add a leaf photo": "\u092a\u0924\u094d\u0924\u0940 \u0915\u0940 \u0924\u0938\u094d\u0935\u0940\u0930 \u091c\u094b\u0921\u093c\u0928\u0947 \u0915\u093e \u0924\u0930\u0940\u0915\u093e \u091a\u0941\u0928\u0947\u0902",
        "Upload an existing photo": "\u092e\u094c\u091c\u0942\u0926\u093e \u0924\u0938\u094d\u0935\u0940\u0930 \u0905\u092a\u0932\u094b\u0921 \u0915\u0930\u0947\u0902",
        "Take a photo with camera": "\u0915\u0948\u092e\u0930\u0947 \u0938\u0947 \u0924\u0938\u094d\u0935\u0940\u0930 \u0932\u0947\u0902",
        "Upload a leaf photograph": "\u092a\u0924\u094d\u0924\u0940 \u0915\u0940 \u0924\u0938\u094d\u0935\u0940\u0930 \u0905\u092a\u0932\u094b\u0921 \u0915\u0930\u0947\u0902",
        "Take a leaf photograph": "\u092a\u0924\u094d\u0924\u0940 \u0915\u0940 \u0924\u0938\u094d\u0935\u0940\u0930 \u0932\u0947\u0902",
        "02 " + chr(183) + " Crop details": "02 " + chr(183) + " \u092b\u0938\u0932 \u0915\u0940 \u091c\u093e\u0928\u0915\u093e\u0930\u0940",
        "Crop": "\u092b\u0938\u0932",
        "Select crop": "\u092b\u0938\u0932 \u091a\u0941\u0928\u0947\u0902",
        "Tomato": "\u091f\u092e\u093e\u091f\u0930",
        "Potato": "\u0906\u0932\u0942",
        "Rice": "\u0927\u093e\u0928",
        "Wheat": "\u0917\u0947\u0939\u0942\u0901",
        "Cotton": "\u0915\u092a\u093e\u0938",
        "Maize": "\u092e\u0915\u094d\u0915\u093e",
        "Chilli": "\u092e\u093f\u0930\u094d\u091a",
        "Auto-identify from image": "\u0924\u0938\u094d\u0935\u0940\u0930 \u0938\u0947 \u0905\u092a\u0928\u0947-\u0906\u092a \u092a\u0939\u091a\u093e\u0928\u0947\u0902",
        "Other": "\u0905\u0928\u094d\u092f",
        "A clear, well-lit photograph helps improve visual observations.": "\u0938\u093e\u092b\u093c \u0914\u0930 \u0905\u091a\u094d\u091b\u0940 \u0930\u094b\u0936\u0928\u0940 \u0935\u093e\u0932\u0940 \u0924\u0938\u094d\u0935\u0940\u0930 \u0938\u0947 \u0932\u0915\u094d\u0937\u0923\u094b\u0902 \u0915\u094b \u0938\u092e\u091d\u0928\u0947 \u092e\u0947\u0902 \u092e\u0926\u0926 \u092e\u093f\u0932\u0924\u0940 \u0939\u0948\u0964",
        "03 " + chr(183) + " Visible symptoms": "03 " + chr(183) + " \u0926\u093f\u0916\u093e\u0908 \u0926\u0947\u0928\u0947 \u0935\u093e\u0932\u0947 \u0932\u0915\u094d\u0937\u0923",
        "Select all observations that apply. Leave blank if you are unsure.": "\u0932\u093e\u0917\u0942 \u0939\u094b\u0928\u0947 \u0935\u093e\u0932\u0947 \u0938\u092d\u0940 \u0932\u0915\u094d\u0937\u0923 \u091a\u0941\u0928\u0947\u0902\u0964 \u0928\u093f\u0936\u094d\u091a\u093f\u0924 \u0928 \u0939\u094b\u0902 \u0924\u094b \u0916\u093e\u0932\u0940 \u091b\u094b\u0921\u093c \u0926\u0947\u0902\u0964",
        "Observed symptoms": "\u0926\u0947\u0916\u0947 \u0917\u090f \u0932\u0915\u094d\u0937\u0923",
        "Yellowing": "\u092a\u0924\u094d\u0924\u094b\u0902 \u0915\u093e \u092a\u0940\u0932\u093e \u0939\u094b\u0928\u093e",
        "Brown spots": "\u092d\u0942\u0930\u0947 \u0927\u092c\u094d\u092c\u0947",
        "Dark spots": "\u0917\u0939\u0930\u0947 \u0927\u092c\u094d\u092c\u0947",
        "White powder-like patches": "\u0938\u092b\u093c\u0947\u0926 \u092a\u093e\u0909\u0921\u0930 \u091c\u0948\u0938\u0947 \u0927\u092c\u094d\u092c\u0947",
        "Curling leaves": "\u092e\u0941\u0921\u093c\u0947 \u0939\u0941\u090f \u092a\u0924\u094d\u0924\u0947",
        "Wilting": "\u092a\u094c\u0927\u0947 \u0915\u093e \u092e\u0941\u0930\u091d\u093e\u0928\u093e",
        "Dry edges": "\u0938\u0942\u0916\u0947 \u0915\u093f\u0928\u093e\u0930\u0947",
        "Holes in leaves": "\u092a\u0924\u094d\u0924\u094b\u0902 \u092e\u0947\u0902 \u091b\u0947\u0926",
        "Unusual growth": "\u0905\u0938\u093e\u092e\u093e\u0928\u094d\u092f \u0935\u093f\u0915\u093e\u0938",
        "Other / unsure": "\u0905\u0928\u094d\u092f / \u0928\u093f\u0936\u094d\u091a\u093f\u0924 \u0928\u0939\u0940\u0902",
        "04 " + chr(183) + " Additional field observations": "04 " + chr(183) + " \u0916\u0947\u0924 \u0915\u0940 \u0905\u0924\u093f\u0930\u093f\u0915\u094d\u0924 \u091c\u093e\u0928\u0915\u093e\u0930\u0940",
        "A little context can help explain what may be happening.": "\u0925\u094b\u0921\u093c\u0940 \u0914\u0930 \u091c\u093e\u0928\u0915\u093e\u0930\u0940 \u0938\u094d\u0925\u093f\u0924\u093f \u0915\u094b \u0938\u092e\u091d\u0928\u0947 \u092e\u0947\u0902 \u092e\u0926\u0926 \u0915\u0930 \u0938\u0915\u0924\u0940 \u0939\u0948\u0964",
        "Additional observations": "\u0905\u0924\u093f\u0930\u093f\u0915\u094d\u0924 \u091c\u093e\u0928\u0915\u093e\u0930\u0940",
        "Generate Observation Assessment": "\u0932\u0915\u094d\u0937\u0923\u094b\u0902 \u0915\u093e \u0906\u0915\u0932\u0928 \u0915\u0930\u0947\u0902",
        "Please select a crop.": "\u0915\u0943\u092a\u092f\u093e \u092b\u0938\u0932 \u091a\u0941\u0928\u0947\u0902\u0964",
        "Please describe at least one observation.": "\u0915\u0943\u092a\u092f\u093e \u0915\u092e-\u0938\u0947-\u0915\u092e \u090f\u0915 \u0932\u0915\u094d\u0937\u0923 \u092c\u0924\u093e\u090f\u0902\u0964",
        "Preparing assessment...": "\u0906\u0915\u0932\u0928 \u0924\u0948\u092f\u093e\u0930 \u0915\u093f\u092f\u093e \u091c\u093e \u0930\u0939\u093e \u0939\u0948...",
        "AgroBridge navigation": "AgroBridge \u0928\u0947\u0935\u093f\u0917\u0947\u0936\u0928",
        "Leaf Analysis": "\u092a\u0924\u094d\u0924\u0940 \u0915\u093e \u0935\u093f\u0936\u094d\u0932\u0947\u0937\u0923",
        "Live Plant Scanner": "\u0932\u093e\u0907\u0935 \u092a\u094c\u0927\u093e \u0938\u094d\u0915\u0948\u0928\u0930",
        "Health Reports": "\u0938\u094d\u0935\u093e\u0938\u094d\u0925\u094d\u092f \u0930\u093f\u092a\u094b\u0930\u094d\u091f",
        "Crop Monitoring": "\u092b\u0938\u0932 \u0915\u0940 \u0928\u093f\u0917\u0930\u093e\u0928\u0940",
        "Treatment Guidance": "\u0926\u0947\u0916\u092d\u093e\u0932 \u0915\u0947 \u0938\u0941\u091d\u093e\u0935",
        "Recent Assessments": "\u0939\u093e\u0932 \u0915\u0947 \u0906\u0915\u0932\u0928",
        "Keep track of crop conditions over time.": "\u0938\u092e\u092f \u0915\u0947 \u0938\u093e\u0925 \u092b\u0938\u0932 \u0915\u0940 \u0938\u094d\u0925\u093f\u0924\u093f \u0915\u093e \u0930\u093f\u0915\u0949\u0930\u094d\u0921 \u0930\u0916\u0947\u0902\u0964",
    }

    AGRO_PUNJABI = {
        "Plant health assessment": "\u0a2a\u0a4c\u0a27\u0a47 \u0a26\u0a40 \u0a38\u0a3f\u0a39\u0a24 \u0a26\u0a3e \u0a2e\u0a41\u0a32\u0a3e\u0a02\u0a15\u0a23",
        "Leaf photograph": "\u0a2a\u0a71\u0a24\u0a47 \u0a26\u0a40 \u0a24\u0a38\u0a35\u0a40\u0a30",
        "Add a clear photograph of the affected plant leaf.": "\u0a2a\u0a4d\u0a30\u0a2d\u0a3e\u0a35\u0a3f\u0a24 \u0a2a\u0a4c\u0a27\u0a47 \u0a26\u0a47 \u0a2a\u0a71\u0a24\u0a47 \u0a26\u0a40 \u0a38\u0a3e\u0a2b\u0a3c \u0a24\u0a38\u0a35\u0a40\u0a30 \u0a32\u0a35\u0a4b\u0964",
        "Choose how to add a leaf photo": "\u0a2a\u0a71\u0a24\u0a47 \u0a26\u0a40 \u0a24\u0a38\u0a35\u0a40\u0a30 \u0a32\u0a3e\u0a09\u0a23 \u0a26\u0a3e \u0a24\u0a30\u0a40\u0a15\u0a3e \u0a1a\u0a41\u0a23\u0a4b",
        "Upload a leaf photograph": "\u0a2a\u0a71\u0a24\u0a47 \u0a26\u0a40 \u0a24\u0a38\u0a35\u0a40\u0a30 \u0a05\u0a2a\u0a32\u0a4b\u0a21 \u0a15\u0a30\u0a4b",
        "Take a leaf photograph": "\u0a2a\u0a71\u0a24\u0a47 \u0a26\u0a40 \u0a24\u0a38\u0a35\u0a40\u0a30 \u0a16\u0a3f\u0a71\u0a1a\u0a4b",
        "Crop details": "\u0a2b\u0a38\u0a32 \u0a26\u0a47 \u0a35\u0a47\u0a30\u0a35\u0a47",
        "Crop": "\u0a2b\u0a38\u0a32",
        "Select crop": "\u0a2b\u0a38\u0a32 \u0a1a\u0a41\u0a23\u0a4b",
        "Tomato": "\u0a1f\u0a2e\u0a3e\u0a1f\u0a30",
        "Potato": "\u0a06\u0a32\u0a42",
        "Rice": "\u0a27\u0a3e\u0a28",
        "Wheat": "\u0a15\u0a23\u0a15",
        "Cotton": "\u0a28\u0a30\u0a2e\u0a3e",
        "Maize": "\u0a2e\u0a71\u0a15\u0a40",
        "Chilli": "\u0a2e\u0a3f\u0a30\u0a1a",
        "Auto-identify from image": "\u0a24\u0a38\u0a35\u0a40\u0a30 \u0a24\u0a4b\u0a02 \u0a06\u0a2a\u0a23\u0a47 \u0a06\u0a2a \u0a2a\u0a1b\u0a3e\u0a23\u0a4b",
        "Other": "\u0a39\u0a4b\u0a30",
        "Visible symptoms": "\u0a26\u0a3f\u0a16\u0a3e\u0a08 \u0a26\u0a47\u0a23 \u0a35\u0a3e\u0a32\u0a47 \u0a32\u0a71\u0a15\u0a3e\u0a23",
        "Yellowing": "\u0a2a\u0a71\u0a24\u0a3f\u0a06\u0a02 \u0a26\u0a3e \u0a2a\u0a40\u0a32\u0a3e \u0a39\u0a4b\u0a23\u0a3e",
        "Brown spots": "\u0a2d\u0a42\u0a30\u0a47 \u0a27\u0a71\u0a2c\u0a47",
        "Dark spots": "\u0a17\u0a39\u0a3f\u0a30\u0a47 \u0a27\u0a71\u0a2c\u0a47",
        "Curling leaves": "\u0a2a\u0a71\u0a24\u0a3f\u0a06\u0a02 \u0a26\u0a3e \u0a2e\u0a41\u0a5c\u0a28\u0a3e",
        "Wilting": "\u0a2a\u0a4c\u0a27\u0a47 \u0a26\u0a3e \u0a2e\u0a41\u0a30\u0a1d\u0a3e\u0a09\u0a23\u0a3e",
        "Dry edges": "\u0a2a\u0a71\u0a24\u0a3f\u0a06\u0a02 \u0a26\u0a47 \u0a38\u0a41\u0a71\u0a15\u0a47 \u0a15\u0a3f\u0a28\u0a3e\u0a30\u0a47",
        "Holes in leaves": "\u0a2a\u0a71\u0a24\u0a3f\u0a06\u0a02 \u0a35\u0a3f\u0a71\u0a1a \u0a1b\u0a47\u0a26",
        "Unusual growth": "\u0a05\u0a38\u0a3e\u0a27\u0a3e\u0a30\u0a23 \u0a35\u0a3e\u0a27\u0a3e",
        "Other / unsure": "\u0a39\u0a4b\u0a30 / \u0a2a\u0a71\u0a15\u0a3e \u0a28\u0a39\u0a40\u0a02",
        "Additional observations": "\u0a39\u0a4b\u0a30 \u0a28\u0a3f\u0a30\u0a40\u0a16\u0a23",
        "Generate Observation Assessment": "\u0a28\u0a3f\u0a30\u0a40\u0a16\u0a23 \u0a26\u0a3e \u0a2e\u0a41\u0a32\u0a3e\u0a02\u0a15\u0a23 \u0a24\u0a3f\u0a06\u0a30 \u0a15\u0a30\u0a4b",
        "Please select a crop.": "\u0a15\u0a3f\u0a30\u0a2a\u0a3e \u0a15\u0a30\u0a15\u0a47 \u0a2b\u0a38\u0a32 \u0a1a\u0a41\u0a23\u0a4b\u0964",
        "Preparing assessment...": "\u0a2e\u0a41\u0a32\u0a3e\u0a02\u0a15\u0a23 \u0a24\u0a3f\u0a06\u0a30 \u0a15\u0a40\u0a24\u0a3e \u0a1c\u0a3e \u0a30\u0a3f\u0a39\u0a3e \u0a39\u0a48...",
        "Leaf Analysis": "\u0a2a\u0a71\u0a24\u0a47 \u0a26\u0a3e \u0a35\u0a3f\u0a38\u0a3c\u0a32\u0a47\u0a38\u0a3c\u0a23",
        "Live Plant Scanner": "\u0a32\u0a3e\u0a08\u0a35 \u0a2a\u0a4c\u0a27\u0a3e \u0a38\u0a15\u0a48\u0a28\u0a30",
        "Health Reports": "\u0a38\u0a3f\u0a39\u0a24 \u0a30\u0a3f\u0a2a\u0a4b\u0a30\u0a1f\u0a3e\u0a02",
        "Crop Monitoring": "\u0a2b\u0a38\u0a32 \u0a26\u0a40 \u0a28\u0a3f\u0a17\u0a30\u0a3e\u0a28\u0a40",
        "Treatment Guidance": "\u0a07\u0a32\u0a3e\u0a1c \u0a32\u0a08 \u0a38\u0a32\u0a3e\u0a39",
        "Recent Assessments": "\u0a39\u0a3e\u0a32\u0a40\u0a06 \u0a2e\u0a41\u0a32\u0a3e\u0a02\u0a15\u0a23",
        "Keep track of crop conditions over time.": "\u0a38\u0a2e\u0a47\u0a02-\u0a38\u0a2e\u0a47\u0a02 \u0a2b\u0a38\u0a32 \u0a26\u0a40 \u0a39\u0a3e\u0a32\u0a24 \u0a26\u0a3e \u0a30\u0a3f\u0a15\u0a3e\u0a30\u0a21 \u0a30\u0a71\u0a16\u0a4b",
    }


    AGRO_RUSSIAN = {'SMART AGRICULTURE': 'УМНОЕ СЕЛЬСКОЕ ХОЗЯЙСТВО', 'PLANT HEALTH': 'ЗДОРОВЬЕ РАСТЕНИЙ', 'Plant health assessment': 'Оценка здоровья растений', 'Start with a clear leaf photograph, then add crop and symptom details.': 'Сделайте чёткое фото листа, затем укажите культуру и её симптомы.', '01 · Leaf photograph': '01 · Фото листа', 'Leaf photograph': 'Фото листа', 'Add a clear photograph of the affected plant leaf.': 'Добавьте чёткое фото поражённого листа растения.', 'Choose how to add a leaf photo': 'Выберите способ добавления фото листа', 'Upload an existing photo': 'Загрузить готовое фото', 'Take a photo with camera': 'Сделать фото камерой', 'Upload a leaf photograph': 'Загрузить фото листа', 'Take a leaf photograph': 'Сфотографировать лист', '02 · Crop details': '02 · Данные о культуре', 'Crop details': 'Данные о культуре', 'Crop': 'Культура', 'Select crop': 'Выберите культуру', 'Tomato': 'Томат', 'Potato': 'Картофель', 'Rice': 'Рис', 'Wheat': 'Пшеница', 'Cotton': 'Хлопок', 'Maize': 'Кукуруза', 'Chilli': 'Перец чили', 'Auto-identify from image': 'Определить по изображению', 'Other': 'Другое', 'A clear, well-lit photograph helps improve visual observations.': 'Чёткое фото при хорошем освещении помогает точнее оценить состояние растения.', '03 · Visible symptoms': '03 · Видимые симптомы', 'Visible symptoms': 'Видимые симптомы', 'Select all observations that apply. Leave blank if you are unsure.': 'Отметьте все подходящие признаки. Если не уверены, оставьте поле пустым.', 'Observed symptoms': 'Наблюдаемые симптомы', 'Yellowing': 'Пожелтение', 'Brown spots': 'Коричневые пятна', 'Dark spots': 'Тёмные пятна', 'White powder-like patches': 'Белый налёт, похожий на порошок', 'Curling leaves': 'Скручивание листьев', 'Wilting': 'Увядание', 'Dry edges': 'Сухие края листьев', 'Holes in leaves': 'Отверстия в листьях', 'Unusual growth': 'Необычный рост', 'Other / unsure': 'Другое / не уверен(а)', '04 · Additional field observations': '04 · Дополнительные наблюдения в поле', 'A little context can help explain what may be happening.': 'Дополнительные сведения помогут лучше понять ситуацию.', 'Additional observations': 'Дополнительные наблюдения', 'Generate Observation Assessment': 'Сформировать оценку наблюдений', 'Please select a crop.': 'Пожалуйста, выберите культуру.', 'Please describe at least one observation.': 'Пожалуйста, опишите хотя бы один признак.', 'Preparing assessment...': 'Подготовка оценки...', 'AgroBridge navigation': 'Навигация AgroBridge', 'Leaf Analysis': 'Анализ листьев', 'Live Plant Scanner': 'Сканер растений в реальном времени', 'Health Reports': 'Отчёты о состоянии растений', 'Crop Monitoring': 'Мониторинг посевов', 'Treatment Guidance': 'Рекомендации по уходу', 'Recent Assessments': 'Последние оценки', 'Keep track of crop conditions over time.': 'Отслеживайте состояние посевов с течением времени.'}

    AGRO_RUSSIAN.update({'Keep a leaf in view. AgroBridge periodically inspects the camera feed and updates its observations automatically.': 'Держите лист в поле зрения. AgroBridge периодически проверяет изображение с камеры и обновляет результаты наблюдений.', 'Camera diagnostics: waiting for processor...': 'Диагностика камеры: ожидание обработки...', 'Incoming camera': 'Входящее изображение с камеры', 'The camera processor is not ready yet.': 'Обработчик камеры ещё не готов.', 'Waiting for a clear camera frame. Try again in a moment.': 'Ожидание чёткого кадра. Повторите попытку через мгновение.', 'Identifying the plant with Pl@ntNet...': 'Определение растения с помощью Pl@ntNet...', 'Plant identification unavailable': 'Определение растения недоступно', 'Latest Pl@ntNet plant matches': 'Последние совпадения Pl@ntNet', 'Based on camera frame': 'На основе кадра камеры', 'This is a tentative identification.': 'Это предварительное определение.', 'Pl@ntNet did not return a plant match for this frame.': 'Pl@ntNet не обнаружил совпадений для этого кадра.', 'No common name supplied': 'Общеупотребительное название не указано', 'similarity': 'сходство', 'Similarity scores are not guaranteed probabilities or confirmed identifications.': 'Показатели сходства не являются гарантированной вероятностью или подтверждённым определением.', 'Waiting for the camera feed...': 'Ожидание видеопотока с камеры...', 'Waiting for the first camera frame...': 'Ожидание первого кадра с камеры...', 'Waiting for a fresh camera frame...': 'Ожидание нового кадра с камеры...', 'The AI response did not contain valid JSON.': 'Ответ ИИ не содержит корректный JSON.', 'Unexpected AI response format.': 'Неожиданный формат ответа ИИ.', 'Latest plant observation': 'Последнее наблюдение за растением', 'Plant identification': 'Определение растения', 'Uncertain': 'Не определено', 'Visible observations': 'Видимые признаки', 'Not provided': 'Не указано', 'No obvious warning signs detected in this frame.': 'На этом кадре явных признаков опасности не обнаружено.', 'CAUTION — Visible symptoms need monitoring.': 'ВНИМАНИЕ — Видимые симптомы требуют наблюдения.', 'HIGH CONCERN — Prompt expert inspection is recommended.': 'ВЫСОКИЙ РИСК — Рекомендуется как можно скорее обратиться к специалисту.', 'UNCERTAIN — The image does not provide enough evidence for a reliable warning.': 'НЕОПРЕДЕЛЁННО — На изображении недостаточно данных для надёжного предупреждения.', 'Warning reason': 'Причина предупреждения', 'Possible causes': 'Возможные причины', 'Not established': 'Не установлено', 'Safe next steps': 'Безопасные дальнейшие действия', 'Inspect the plant again in clear lighting.': 'Повторно осмотрите растение при хорошем освещении.', 'Audible warning generated': 'Создано звуковое предупреждение', 'AI-assisted visual observation, not a confirmed diagnosis. Frames are sampled periodically, not analysed continuously.': 'Визуальное наблюдение с помощью ИИ, а не подтверждённый диагноз. Кадры анализируются периодически, а не непрерывно.', 'Live observation failed': 'Не удалось выполнить наблюдение в реальном времени', 'No automatic disease alert was triggered because the observation could not be reliably classified.': 'Автоматическое предупреждение о заболевании не создано, поскольку результаты наблюдения не удалось надёжно классифицировать.'})


    def agro_tr(value):
        if agro_language == "Hindi":
            return AGRO_HINDI.get(value, value)
        if agro_language == "Punjabi":
            return AGRO_PUNJABI.get(value, value)
        if agro_language == "Russian":
            return AGRO_RUSSIAN.get(value, value)
        return value

    st.markdown("""
    <style>

/* AGROBRIDGE - PREMIUM BOTANICAL DESIGN SYSTEM */
 .agro-hero { position:relative; overflow:hidden; padding:46px 44px 42px; border:1px solid rgba(255,255,255,.16); border-radius:30px; background:radial-gradient(ellipse at 88% 8%,rgba(194,224,164,.22),transparent 32%),linear-gradient(125deg,#102c21 0%,#174832 55%,#286747 100%); color:#fff; margin:8px 0 28px; box-shadow:0 18px 48px rgba(22,59,39,.16); }
.agro-hero:after { content: "✳"; position:absolute; right:42px; top:-28px; color:rgba(235,247,222,.10); font-size:190px; line-height:1; pointer-events:none; }
.agro-eyebrow { color:#c8e5b6; font-size:.72rem; font-weight:750; letter-spacing:2.5px; text-transform:uppercase; margin-bottom:15px; }
.agro-hero h1 { color:#fff!important; font-size:clamp(2.2rem,4vw,3.15rem); font-weight:760; letter-spacing:-1.8px; margin:0 0 13px; line-height:1.08; }
.agro-hero p { color:#e2eee4!important; font-size:1.04rem; line-height:1.75; max-width:680px; margin:0; }
.agro-card { padding:24px; border:1px solid #e7ece4; border-radius:22px; background:rgba(255,255,255,.82); box-shadow:0 8px 28px rgba(31,58,39,.045); margin-bottom:18px; }
div[data-testid="stAppViewContainer"] { background:#f6f7f2; }
div[data-testid="stMainBlockContainer"] { padding-top:2rem; padding-bottom:3rem; max-width:1440px; }
h1,h2,h3 { letter-spacing:-.7px; }
h2 { color:#183d2b; font-weight:720; }
h3 { color:#234a35; font-weight:680; }
p, label, [data-testid="stCaptionContainer"] { color:#526458; }
.stTabs [data-baseweb="tab-list"] { gap:7px; padding:7px; border:1px solid #e6ebe3; border-radius:17px; background:#ecefe8; }
.stTabs [data-baseweb="tab"] { height:46px; padding:0 17px; border-radius:12px; color:#657468; font-size:.88rem; font-weight:650; transition:all .2s ease; }
.stTabs [data-baseweb="tab"]:hover { color:#214b34; background:rgba(255,255,255,.65); }
.stTabs [data-baseweb="tab"][aria-selected="true"] { color:#17452f; background:#fff; box-shadow:0 2px 9px rgba(30,58,38,.09); }
.stTabs [data-baseweb="tab-highlight"] { background:transparent; }
.stTabs [data-baseweb="tab-panel"] { padding-top:27px; }
section.main .stButton > button {
    position:relative; isolation:isolate; overflow:hidden;
    min-height:49px; padding:0 20px;
    border:1px solid rgba(115,190,143,.48);
    border-radius:16px;
    color:#174b32; font-weight:720; letter-spacing:.01em;
    background:
        radial-gradient(120% 130% at 12% 0%,rgba(255,255,255,.96),transparent 48%),
        radial-gradient(100% 120% at 100% 100%,rgba(105,210,145,.20),transparent 58%),
        linear-gradient(145deg,#f5fff7 0%,#e5f5e9 48%,#d8eddf 100%);
    box-shadow:
        inset 0 1.5px 1px rgba(255,255,255,.98),
        inset 0 -2px 3px rgba(42,112,69,.10),
        0 0 0 1px rgba(76,164,105,.08),
        0 5px 10px rgba(27,91,53,.09),
        0 10px 22px rgba(27,91,53,.08);
    text-shadow:0 1px 0 rgba(255,255,255,.65);
    transition:transform .22s cubic-bezier(.2,.75,.25,1),box-shadow .22s ease,
               border-color .22s ease,filter .22s ease;
}
section.main .stButton > button:hover {
    border-color:rgba(67,157,101,.72); color:#103d27;
    background:
        radial-gradient(120% 130% at 12% 0%,rgba(255,255,255,.98),transparent 48%),
        radial-gradient(100% 120% at 100% 100%,rgba(66,205,126,.25),transparent 58%),
        linear-gradient(145deg,#f4fff6 0%,#d9f2e1 48%,#c8e9d3 100%);
    box-shadow:inset 0 1.5px 1px rgba(255,255,255,.98),
        inset 0 -2px 3px rgba(42,112,69,.12),
        0 0 0 1px rgba(76,164,105,.13),
        0 8px 15px rgba(27,91,53,.12),
        0 14px 28px rgba(27,91,53,.12),
        0 0 18px rgba(76,190,119,.13);
    transform:translateY(-2px);
}
section.main .stButton > button:active { transform:translateY(1px) scale(.985); filter:saturate(1.08); }
section.main .stButton > button:focus-visible { outline:3px solid rgba(68,170,105,.28); outline-offset:3px; }
section.main .stButton > button[kind="primary"] {
    color:#f4fff7; border:1px solid rgba(164,255,199,.55);
    background:
        radial-gradient(125% 110% at 12% 0%,rgba(190,255,218,.52),transparent 43%),
        radial-gradient(90% 120% at 100% 100%,rgba(0,255,145,.22),transparent 58%),
        linear-gradient(145deg,#269966 0%,#08734b 48%,#06462f 100%);
    text-shadow:0 1px 2px rgba(0,35,19,.35);
    box-shadow:inset 0 1.5px 1px rgba(255,255,255,.34),
        inset 0 -2px 3px rgba(0,25,14,.28),
        0 0 0 1px rgba(40,190,111,.15),
        0 6px 13px rgba(0,83,48,.20),
        0 12px 25px rgba(0,83,48,.15),
        0 0 17px rgba(42,210,125,.12);
}
section.main .stButton > button[kind="primary"]:hover {
    color:#fff; border-color:rgba(174,255,207,.78);
    background:
        radial-gradient(125% 110% at 12% 0%,rgba(210,255,229,.62),transparent 43%),
        radial-gradient(90% 120% at 100% 100%,rgba(0,255,145,.28),transparent 58%),
        linear-gradient(145deg,#31ad75 0%,#098557 48%,#075337 100%);
    box-shadow:inset 0 1.5px 1px rgba(255,255,255,.42),
        inset 0 -2px 3px rgba(0,25,14,.25),
        0 0 0 1px rgba(40,190,111,.20),
        0 9px 17px rgba(0,83,48,.23),
        0 16px 30px rgba(0,83,48,.18),
        0 0 23px rgba(42,210,125,.19);
}
[data-testid="stFileUploader"] section { border:1px dashed #b6cbb5; border-radius:18px; background:#f8faf6; padding:18px; }
[data-testid="stFileUploader"] section:hover { border-color:#548363; background:#f2f7f0; }
[data-testid="stCameraInput"] { border:1px solid #e5ebe2; border-radius:18px; padding:14px; background:#fff; }
[data-testid="stSelectbox"] [data-baseweb="select"] > div,[data-testid="stMultiSelect"] [data-baseweb="select"] > div { border-radius:12px; border-color:#dfe6dc; background:#fff; min-height:44px; }
[data-testid="stTextArea"] textarea,[data-testid="stTextInput"] input,[data-testid="stDateInput"] input { border:1px solid #dfe6dc; border-radius:12px; background:#fff; }
[data-testid="stTextArea"] textarea:focus,[data-testid="stTextInput"] input:focus { border-color:#659274; box-shadow:0 0 0 3px rgba(76,131,91,.10); }
[data-testid="stAlert"] { border-radius:15px; border:1px solid #e6ebe3; }
[data-testid="stImage"] img { border-radius:17px; }
[data-testid="stMetric"] { padding:17px 19px; border:1px solid #e7ece4; border-radius:17px; background:#fff; box-shadow:0 5px 18px rgba(31,58,39,.035); }
[data-testid="stExpander"] { border:1px solid #e5ebe2; border-radius:15px; background:rgba(255,255,255,.8); }
@media(max-width:760px) { .agro-hero { padding:30px 24px; border-radius:22px; } .agro-hero:after { right:8px; top:0; font-size:105px; } .stTabs [data-baseweb="tab-list"] { gap:3px; overflow-x:auto; } .stTabs [data-baseweb="tab"] { padding:0 10px; font-size:.78rem; } }
@media(prefers-reduced-motion:no-preference) { .agro-hero { animation:agroReveal .65s ease both; } @keyframes agroReveal { from { opacity:0; transform:translateY(9px); } to { opacity:1; transform:translateY(0); } } }
    [data-testid=stSegmentedControl] { animation: agroControlIn .45s ease both; }
    [data-testid=stSegmentedControl] [role=radiogroup] { display:flex; flex-wrap:wrap; gap:6px; padding:6px; border:1px solid #dfe8dc; border-radius:18px; background:#e9eee7; }
    [data-testid=stSegmentedControl] [role=radio] { min-height:40px; padding:9px 15px; border:1px solid transparent; border-radius:13px; color:#526458; font-weight:650; transition:all .22s ease; }
    [data-testid=stSegmentedControl] [role=radio][aria-checked=true] { color:#fff; background:linear-gradient(135deg,#174832,#286747); border-color:#174832; box-shadow:0 4px 12px rgba(23,72,50,.16); }
    [data-testid=stSegmentedControl] [role=radio]:hover { transform:translateY(-1px); background:#fff; color:#174832; }
    @keyframes agroControlIn { from { opacity:0; transform:translateY(5px); } to { opacity:1; transform:translateY(0); } }

/* PREMIUM DEPTH & MOTION */
@media (prefers-reduced-motion: no-preference) {
  [data-testid=stVerticalBlockBorderWrapper] {
    position:relative; overflow:hidden; border-radius:22px !important;
    border:1px solid rgba(222,233,220,.95) !important;
    background:linear-gradient(145deg,rgba(255,255,255,.98),rgba(247,250,245,.96)) !important;
    box-shadow:0 2px 5px rgba(24,55,35,.025),0 8px 22px rgba(24,55,35,.055),0 18px 38px rgba(24,55,35,.045),inset 0 1px 0 rgba(255,255,255,.95) !important;
    transition:transform .32s cubic-bezier(.2,.7,.2,1),box-shadow .32s ease,border-color .32s ease !important;
    animation:agroCardEntrance .55s cubic-bezier(.2,.7,.2,1) both;
  }
  [data-testid=stVerticalBlockBorderWrapper]:hover {
    transform:translateY(-5px) scale(1.006);
    border-color:#c4d7c2 !important;
    box-shadow:0 4px 9px rgba(24,55,35,.04),0 14px 30px rgba(24,55,35,.09),0 28px 55px rgba(24,55,35,.075),inset 0 1px 0 rgba(255,255,255,1) !important;
  }
  [data-testid=stVerticalBlockBorderWrapper]:active { transform:translateY(-1px) scale(.998); }
  [data-testid=stVerticalBlockBorderWrapper]::before {
    content:""; position:absolute; inset:0; border-radius:inherit; pointer-events:none;
    background:linear-gradient(125deg,rgba(255,255,255,.5),transparent 35%,transparent 72%,rgba(218,237,215,.16));
    opacity:.55; transition:opacity .3s ease;
  }
  [data-testid=stVerticalBlockBorderWrapper]:hover::before { opacity:1; }
  [data-testid=stMetric] {
    border:1px solid #e3ebe1 !important; border-radius:19px !important;
    background:linear-gradient(150deg,#fff 0%,#f8faf7 100%) !important;
    box-shadow:0 3px 7px rgba(25,58,39,.035),0 10px 25px rgba(25,58,39,.055),inset 0 1px 0 #fff !important;
    transition:transform .28s ease,box-shadow .28s ease,border-color .28s ease !important;
    animation:agroCardEntrance .6s ease both;
  }
  [data-testid=stMetric]:hover { transform:translateY(-4px); border-color:#c6d8c4 !important; box-shadow:0 7px 15px rgba(25,58,39,.055),0 17px 32px rgba(25,58,39,.075) !important; }
  [data-testid=stImage] img { transition:transform .45s cubic-bezier(.2,.7,.2,1),box-shadow .35s ease; box-shadow:0 6px 22px rgba(23,48,32,.09); }
  [data-testid=stImage] img:hover { transform:scale(1.012); box-shadow:0 12px 32px rgba(23,48,32,.13); }
  [data-testid=stFileUploader] section,[data-testid=stCameraInput] { transition:transform .25s ease,box-shadow .25s ease,border-color .25s ease,background .25s ease !important; box-shadow:inset 0 1px 0 rgba(255,255,255,.8),0 5px 16px rgba(25,58,39,.035); }
  [data-testid=stFileUploader] section:hover,[data-testid=stCameraInput]:hover { transform:translateY(-2px); box-shadow:0 8px 22px rgba(25,58,39,.065); }
  /* Emerald button depth is retained on smaller screens. */
  @keyframes agroCardEntrance { from { opacity:0; transform:translateY(12px); } to { opacity:1; transform:translateY(0); } }
}
@media(prefers-reduced-motion:reduce) {
  [data-testid=stVerticalBlockBorderWrapper],[data-testid=stMetric],[data-testid=stImage] img { animation:none !important; transition:none !important; transform:none !important; }
}

/* AGRO TRUE 3D SURFACES */
@media (prefers-reduced-motion: no-preference) {
  [data-testid=stVerticalBlockBorderWrapper] {
    perspective:1200px; transform-style:preserve-3d;
    border:1px solid #dce8dc !important; border-radius:24px !important;
    background:linear-gradient(155deg,#ffffff 0%,#fbfdfb 38%,#f1f6f0 100%) !important;
    box-shadow:0 1px 0 #fff inset,0 -1px 0 rgba(206,220,205,.4) inset,0 3px 0 #e8efe7,0 5px 0 #e1eae0,0 8px 0 #d8e4d7,0 12px 24px rgba(27,57,37,.09),0 24px 48px rgba(27,57,37,.055) !important;
    transform:translateZ(0) rotateX(0deg); transform-style:preserve-3d;
    transition:transform .42s cubic-bezier(.2,.7,.2,1),box-shadow .42s ease,border-color .3s ease !important;
  }
  [data-testid=stVerticalBlockBorderWrapper] > div { transform:translateZ(8px); }
  [data-testid=stVerticalBlockBorderWrapper]::before {
    content:""; position:absolute; inset:0; border-radius:inherit; pointer-events:none; z-index:0;
    background:linear-gradient(135deg,rgba(255,255,255,.88) 0%,rgba(255,255,255,.16) 26%,transparent 55%,rgba(207,226,204,.24) 100%);
    box-shadow:inset 0 1px 0 rgba(255,255,255,.95),inset 1px 0 0 rgba(255,255,255,.6);
  }
  [data-testid=stVerticalBlockBorderWrapper]:hover {
    transform:perspective(1200px) translateY(-8px) rotateX(2deg) rotateY(-.7deg) scale(1.008) !important;
    border-color:#b9d0b8 !important;
    box-shadow:0 1px 0 #fff inset,0 -1px 0 #d5e2d4 inset,0 4px 0 #e2ece0,0 7px 0 #d5e3d4,0 11px 0 #cbdcc9,0 18px 35px rgba(24,56,36,.14),0 35px 65px rgba(24,56,36,.10) !important;
  }
  [data-testid=stVerticalBlockBorderWrapper]:active { transform:perspective(1200px) translateY(-2px) scale(.998) !important; }
  [data-testid=stMetric] {
    transform-style:preserve-3d; border:1px solid #dce8dc !important; border-radius:21px !important;
    background:linear-gradient(145deg,#fff 0%,#f5f9f4 100%) !important;
    box-shadow:0 1px 0 #fff inset,0 3px 0 #e4ede3,0 6px 0 #d8e5d7,0 10px 23px rgba(26,57,37,.075) !important;
    transition:transform .35s ease,box-shadow .35s ease !important;
  }
  [data-testid=stMetric]:hover { transform:translateY(-6px) rotateX(3deg) !important; box-shadow:0 1px 0 #fff inset,0 4px 0 #e0eae0,0 8px 0 #d2e0d1,0 16px 32px rgba(26,57,37,.12) !important; }
}
@media(prefers-reduced-motion:reduce) {
  [data-testid=stVerticalBlockBorderWrapper],[data-testid=stMetric] { transition:none !important; transform:none !important; }
}

/* AGROBRIDGE - LEARNING STUDIO MOTION */
@media (prefers-reduced-motion: no-preference) {
.st-key-agro_leaf_photo_card,.st-key-agro_crop_details_card,.st-key-agro_symptoms_card,.st-key-agro_field_notes_card {
 position:relative !important; isolation:isolate; overflow:visible !important;
 transform:translateY(0); transform-style:flat;
 border:1px solid rgba(255,255,255,.9) !important;
 border-radius:25px !important;
 background:linear-gradient(145deg,#ffffff 0%,#fbfdf9 50%,#f3f7f1 100%) !important;
 box-shadow:0 2px 5px rgba(28,60,39,.04),0 6px 18px rgba(28,60,39,.055) !important;
 transition:transform .26s ease,box-shadow .26s ease,border-color .26s ease !important;
}
.st-key-agro_leaf_photo_card:hover,.st-key-agro_crop_details_card:hover,.st-key-agro_symptoms_card:hover,.st-key-agro_field_notes_card:hover {
 transform:translateY(-5px) !important;
 border-color:#c8d8ca !important;
 box-shadow:0 15px 32px rgba(35,75,54,.11) !important;
}
}
@media(prefers-reduced-motion:reduce) {
.st-key-agro_leaf_photo_card,.st-key-agro_crop_details_card,.st-key-agro_symptoms_card,.st-key-agro_field_notes_card {animation:none!important;transition:none!important;transform:none!important}
}

/* PREMIUM ASSESSMENT RESULT SURFACES */
.st-key-agro_assessment_result_card,.st-key-agro_latest_assessment_card {
 padding:26px 28px !important;
 margin:18px 0 24px !important;
 border:1px solid #dfe9dc !important;
 border-radius:24px !important;
 background:linear-gradient(145deg,#ffffff 0%,#fbfdf9 58%,#f2f7ef 100%) !important;
 box-shadow:0 3px 8px rgba(27,59,37,.035),0 12px 30px rgba(27,59,37,.065),inset 0 1px 0 rgba(255,255,255,.95) !important;
}
.st-key-agro_assessment_result_card h3,.st-key-agro_latest_assessment_card h3 {
 color:#1d5035 !important;
 font-weight:760 !important;
 letter-spacing:-.6px !important;
 padding-bottom:12px !important;
 margin-bottom:17px !important;
 border-bottom:1px solid #e7eee4 !important;
}
.st-key-agro_assessment_result_card p,.st-key-agro_latest_assessment_card p {
 color:#46594b;
 line-height:1.8;
}
@media(max-width:760px) {
 .st-key-agro_assessment_result_card,.st-key-agro_latest_assessment_card {padding:19px 17px !important;border-radius:19px !important}
}

.agro-chat-row { display:flex; width:100%; margin:14px 0; }
.agro-chat-user { justify-content:flex-end; }
.agro-chat-assistant { justify-content:flex-start; }
.agro-chat-bubble { max-width:min(78%,680px); padding:15px 19px; border-radius:19px; font-size:.96rem; line-height:1.7; overflow-wrap:anywhere; box-shadow:0 5px 16px rgba(25,55,35,.055); }
.agro-user-bubble { color:#fff; background:linear-gradient(135deg,#174832,#286747); border:1px solid #245c3e; border-bottom-right-radius:6px; }
.agro-assistant-bubble { color:#294333; background:linear-gradient(145deg,#fff,#f4f8f2); border:1px solid #e0e9de; border-bottom-left-radius:6px; }
.agro-chat-label { font-size:.66rem; font-weight:800; letter-spacing:1.25px; margin-bottom:6px; opacity:.78; }
[data-testid="stChatInput"] { width:100% !important; max-width:900px !important; margin-left:auto !important; margin-right:auto !important; }
[data-testid="stBottom"] { background:transparent !important; }\n[data-testid="stBottom"] > div { max-width:900px !important; margin-left:auto !important; margin-right:auto !important; background:transparent !important; box-shadow:none !important; }\n[data-testid="stChatInput"] { width:100% !important; max-width:900px !important; background:#fff !important; border:0 !important; outline:0 !important; box-shadow:none !important; border-radius:18px !important; padding:4px 8px !important; }\n[data-testid="stBottom"] [data-testid="stChatInput"] > div { background:#fff !important; border-radius:16px !important; }
[data-testid="stChatInput"] textarea { background:transparent !important; color:#294333 !important; border:0 !important; outline:0 !important; box-shadow:none !important; border-radius:0 !important; opacity:1 !important; }
[data-testid="stChatInput"] { background:#fff !important; border:0 !important; outline:0 !important; box-shadow:none !important; }
.agro-user-bubble, .agro-user-bubble * { color:#fff !important; }
.st-key-agro_chat_panel { border-radius:24px !important; }
@media(max-width:600px) { .agro-chat-bubble { max-width:91%; padding:12px 14px; } }
\n
/* AGROBRIDGE_EMERALD_NAV_AND_BUTTONS_V1 */

/* Action buttons: high-contrast liquid emerald */
section.main .stButton > button {
    color: #FFFFFF !important;
    font-weight: 750 !important;
    text-shadow: 0 1px 2px rgba(0,35,20,.38) !important;
    background:
        radial-gradient(120% 100% at 12% 0%,rgba(190,255,218,.48),transparent 45%),
        linear-gradient(145deg,#269966 0%,#08734b 52%,#06452f 100%) !important;
    border: 1px solid rgba(130,235,170,.68) !important;
    border-radius: 16px !important;
    box-shadow:
        inset 0 1px 1px rgba(255,255,255,.38),
        inset 0 -2px 3px rgba(0,30,15,.25),
        0 5px 12px rgba(0,83,48,.17),
        0 10px 24px rgba(0,83,48,.12) !important;
}
section.main .stButton > button p,
section.main .stButton > button span,
section.main .stButton > button div {
    color: #FFFFFF !important;
}
section.main .stButton > button:hover {
    color: #FFFFFF !important;
    border-color: rgba(150,255,190,.9) !important;
    filter: brightness(1.12) saturate(1.08);
    transform: translateY(-2px);
    box-shadow:
        inset 0 1px 1px rgba(255,255,255,.45),
        0 8px 18px rgba(0,83,48,.22),
        0 0 20px rgba(50,210,125,.18) !important;
}
section.main .stButton > button:active {
    transform: translateY(1px) scale(.985);
}

/* Navigation and photo-source choices: separate glass buttons */
section.main [data-testid="stSegmentedControl"] {
    width: 100% !important;
    background: transparent !important;
}
section.main [data-testid="stSegmentedControl"] [role="radiogroup"] {
    display: flex !important;
    flex-wrap: wrap !important;
    align-items: stretch !important;
    justify-content: flex-start !important;
    gap: 10px !important;
    padding: 5px 2px 9px !important;
    background: transparent !important;
    border: 0 !important;
}
section.main [data-testid="stSegmentedControl"] [role="radio"] {
    flex: 1 1 145px !important;
    min-width: 0 !important;
    min-height: 49px !important;
    padding: 10px 15px !important;
    display: flex !important;
    align-items: center !important;
    justify-content: center !important;
    text-align: center !important;
    white-space: normal !important;
    border-radius: 15px !important;
    border: 1px solid rgba(112,169,128,.34) !important;
    color: #24543A !important;
    background:
        radial-gradient(120% 100% at 10% 0%,rgba(255,255,255,.96),transparent 52%),
        linear-gradient(145deg,rgba(249,255,250,.97),rgba(226,242,231,.94)) !important;
    box-shadow:
        inset 0 1px 1px rgba(255,255,255,.95),
        inset 0 -1px 2px rgba(55,115,72,.08),
        0 4px 11px rgba(35,85,49,.07) !important;
    font-weight: 720 !important;
    transition: all .22s ease !important;
}
section.main [data-testid="stSegmentedControl"] [role="radio"] *,
section.main [data-testid="stSegmentedControl"] [role="radio"] p {
    color: inherit !important;
    font-weight: inherit !important;
}
section.main [data-testid="stSegmentedControl"] [role="radio"]:hover {
    border-color: rgba(54,151,91,.65) !important;
    background: linear-gradient(145deg,#f4fff6,#d9f1e0) !important;
    transform: translateY(-2px);
    box-shadow: 0 7px 16px rgba(35,100,55,.12) !important;
}
section.main [data-testid="stSegmentedControl"] [role="radio"][aria-checked="true"] {
    color: #FFFFFF !important;
    border-color: rgba(157,255,195,.65) !important;
    background:
        radial-gradient(120% 100% at 12% 0%,rgba(190,255,218,.43),transparent 45%),
        linear-gradient(145deg,#269966,#08734b 55%,#06452f) !important;
    box-shadow:
        inset 0 1px 1px rgba(255,255,255,.35),
        inset 0 -2px 3px rgba(0,30,15,.2),
        0 5px 13px rgba(0,83,48,.19),
        0 0 16px rgba(50,190,110,.12) !important;
}
section.main [data-testid="stSegmentedControl"] [role="radio"][aria-checked="true"] *,
section.main [data-testid="stSegmentedControl"] [role="radio"][aria-checked="true"] p {
    color: #FFFFFF !important;
}
@media(max-width:640px) {
    section.main [data-testid="stSegmentedControl"] [role="radio"] {
        flex: 1 1 125px !important;
        min-height: 46px !important;
    }
}


/* AGROBRIDGE_LIQUID_EMERALD_SEGMENTS_V2 */

/* Only the segmented controls inside AgroBridge's main content */
section.main [data-testid="stSegmentedControl"] [data-baseweb="button-group"] {
    display: flex !important;
    flex-wrap: wrap !important;
    gap: 12px !important;
    background: transparent !important;
    border: 0 !important;
    padding: 7px 2px 12px !important;
    width: 100% !important;
}

section.main [data-testid="stSegmentedControl"] button,
section.main [data-testid="stSegmentedControl"] [role="radio"] {
    flex: 1 1 145px !important;
    min-height: 54px !important;
    margin: 0 !important;
    padding: 12px 17px !important;
    border: 1px solid rgba(91, 145, 111, .42) !important;
    border-radius: 17px !important;
    background: linear-gradient(
        145deg,
        rgba(255,255,255,.96),
        rgba(218,240,225,.78)
    ) !important;
    color: #174b35 !important;
    font-weight: 700 !important;
    box-shadow:
        inset 0 1px 1px rgba(255,255,255,.95),
        inset 0 -1px 2px rgba(65,115,80,.08),
        0 6px 15px rgba(30,85,52,.10) !important;
    transition: all .22s ease !important;
    white-space: normal !important;
}

section.main [data-testid="stSegmentedControl"] button:hover,
section.main [data-testid="stSegmentedControl"] [role="radio"]:hover {
    border-color: rgba(44,125,76,.65) !important;
    background: linear-gradient(
        145deg,
        rgba(239,255,244,.98),
        rgba(196,231,207,.92)
    ) !important;
    box-shadow:
        inset 0 1px 2px rgba(255,255,255,.95),
        0 9px 21px rgba(30,100,57,.16) !important;
    transform: translateY(-2px) !important;
}

/* Selected emerald-glass button */
section.main [data-testid="stSegmentedControl"] button[aria-pressed="true"],
section.main [data-testid="stSegmentedControl"] button[aria-checked="true"],
section.main [data-testid="stSegmentedControl"] button[data-selected="true"],
section.main [data-testid="stSegmentedControl"] [role="radio"][aria-checked="true"] {
    background: linear-gradient(
        145deg,
        #287b50,
        #145438 58%,
        #0e422e
    ) !important;
    color: #ffffff !important;
    border: 1px solid rgba(190,255,210,.58) !important;
    box-shadow:
        inset 0 1px 1px rgba(255,255,255,.32),
        inset 0 -3px 7px rgba(0,0,0,.13),
        0 8px 20px rgba(17,91,52,.27),
        0 0 13px rgba(74,173,111,.13) !important;
}

/* Keep text readable in both states */
section.main [data-testid="stSegmentedControl"] button *,
section.main [data-testid="stSegmentedControl"] [role="radio"] * {
    color: inherit !important;
    font-weight: 700 !important;
}

@media (max-width: 640px) {
    section.main [data-testid="stSegmentedControl"] [data-baseweb="button-group"] {
        gap: 8px !important;
    }
    section.main [data-testid="stSegmentedControl"] button,
    section.main [data-testid="stSegmentedControl"] [role="radio"] {
        flex-basis: 100px !important;
        min-height: 50px !important;
        padding: 10px !important;
        border-radius: 15px !important;
    }
}


/* AGROBRIDGE_LIQUID_EMERALD_SEGMENTS_V3 */

/* Main content only ? both supported Streamlit main wrappers */
:is(section.main, [data-testid="stMain"])
[data-testid="stSegmentedControl"] {
    width: 100% !important;
}

/* Space the individual choices */
:is(section.main, [data-testid="stMain"])
[data-testid="stSegmentedControl"] :is(
    [role="radiogroup"],
    [data-baseweb="button-group"]
) {
    display: flex !important;
    flex-wrap: wrap !important;
    gap: 12px !important;
    background: transparent !important;
    border: none !important;
    padding: 8px 2px 14px !important;
}

/* Individual glass buttons ? radio labels, radios and buttons */
:is(section.main, [data-testid="stMain"])
[data-testid="stSegmentedControl"] :is(
    label,
    button,
    [role="radio"]
) {
    flex: 1 1 145px !important;
    min-height: 55px !important;
    display: flex !important;
    align-items: center !important;
    justify-content: center !important;
    padding: 12px 17px !important;
    border: 1px solid rgba(78, 139, 99, .48) !important;
    border-radius: 18px !important;
    background: linear-gradient(
        145deg,
        rgba(255,255,255,.97),
        rgba(207,235,216,.82)
    ) !important;
    color: #174b35 !important;
    font-weight: 750 !important;
    box-shadow:
        inset 0 1px 2px rgba(255,255,255,.95),
        inset 0 -2px 4px rgba(44,100,62,.08),
        0 7px 17px rgba(25,83,48,.12) !important;
    transition: all .22s ease !important;
}

/* Text must inherit the correct contrast */
:is(section.main, [data-testid="stMain"])
[data-testid="stSegmentedControl"] :is(
    label, button, [role="radio"]
) * {
    color: inherit !important;
    font-weight: 700 !important;
}

/* Hover reflection */
:is(section.main, [data-testid="stMain"])
[data-testid="stSegmentedControl"] :is(
    label, button, [role="radio"]
):hover {
    border-color: rgba(36,123,72,.75) !important;
    background: linear-gradient(
        145deg,
        #f3fff6,
        #c5e9d0
    ) !important;
    box-shadow:
        inset 0 1px 2px rgba(255,255,255,.95),
        0 10px 23px rgba(24,103,55,.18) !important;
    transform: translateY(-2px) !important;
}

/* Selected liquid emerald state */
:is(section.main, [data-testid="stMain"])
[data-testid="stSegmentedControl"] :is(
    [role="radio"][aria-checked="true"],
    button[aria-pressed="true"],
    button[aria-checked="true"],
    label:has(input:checked)
) {
    background: linear-gradient(
        145deg,
        #399565 0%,
        #176541 52%,
        #10452f 100%
    ) !important;
    color: #ffffff !important;
    border: 1px solid rgba(196,255,215,.72) !important;
    box-shadow:
        inset 0 1px 2px rgba(255,255,255,.38),
        inset 0 -3px 7px rgba(0,0,0,.15),
        0 9px 22px rgba(15,89,49,.28),
        0 0 15px rgba(73,181,112,.17) !important;
}

@media (max-width: 640px) {
    :is(section.main, [data-testid="stMain"])
    [data-testid="stSegmentedControl"] :is(
        label, button, [role="radio"]
    ) {
        flex-basis: 110px !important;
        min-height: 50px !important;
        padding: 10px !important;
        border-radius: 15px !important;
    }
}




/* AGROBRIDGE_PALE_LIQUID_EMERALD_V4 */

/* Navigation, photo selection and assessment action */
section.main :is(
    [class*="st-key-agro_nav_button_"],
    [class*="st-key-agro_photo_upload_button"],
    [class*="st-key-agro_photo_camera_button"]
) .stButton > button,
section.main .st-key-agro_assess .stButton > button {
    position: relative !important;
    isolation: isolate !important;
    overflow: hidden !important;
    width: 100% !important;
    min-height: 60px !important;
    padding: 13px 12px !important;
    border: 1px solid rgba(91, 205, 137, .85) !important;
    border-radius: 18px !important;
    background:
        radial-gradient(ellipse at 50% -15%,
            rgba(174,255,202,.62), transparent 68%),
        linear-gradient(155deg,
            #b4e9c6 0%,
            #70c994 34%,
            #31895b 72%,
            #17613d 100%
        ) !important;
    color: #073c25 !important;
    font-size: 14px !important;
    font-weight: 800 !important;
    white-space: normal !important;
    text-shadow: 0 1px 1px rgba(255,255,255,.35) !important;
    box-shadow:
        inset 0 2px 3px rgba(255,255,255,.92),
        inset 0 -4px 9px rgba(16,91,49,.24),
        inset 0 0 0 1px rgba(255,255,255,.24),
        0 0 0 1px rgba(47,193,104,.28),
        0 5px 13px rgba(29,125,69,.20),
        0 10px 22px rgba(24,100,54,.12) !important;
    transition: all .22s ease !important;
}

/* Glossy upper reflection */
section.main :is(
    [class*="st-key-agro_nav_button_"],
    [class*="st-key-agro_photo_upload_button"],
    [class*="st-key-agro_photo_camera_button"]
) .stButton > button::before,
section.main .st-key-agro_assess .stButton > button::before {
    content: "" !important;
    position: absolute !important;
    pointer-events: none !important;
    z-index: 0 !important;
    inset: 1px 2px auto !important;
    height: 48% !important;
    border-radius: 16px 16px 50% 50% !important;
    background: linear-gradient(
        180deg,
        rgba(255,255,255,.78),
        rgba(255,255,255,.25) 48%,
        transparent
    ) !important;
}

/* Fine inner glass bevel */
section.main :is(
    [class*="st-key-agro_nav_button_"],
    [class*="st-key-agro_photo_upload_button"],
    [class*="st-key-agro_photo_camera_button"]
) .stButton > button::after,
section.main .st-key-agro_assess .stButton > button::after {
    content: "" !important;
    position: absolute !important;
    pointer-events: none !important;
    z-index: 0 !important;
    inset: 2px !important;
    border: 1px solid rgba(255,255,255,.48) !important;
    border-radius: 15px !important;
}

section.main :is(
    [class*="st-key-agro_nav_button_"],
    [class*="st-key-agro_photo_upload_button"],
    [class*="st-key-agro_photo_camera_button"]
) .stButton > button > div,
section.main .st-key-agro_assess .stButton > button > div {
    position: relative !important;
    z-index: 2 !important;
}

/* Selected navigation and photo choices: richer emerald */
section.main :is(
    [class*="st-key-agro_nav_button_"],
    [class*="st-key-agro_photo_upload_button"],
    [class*="st-key-agro_photo_camera_button"]
) .stButton > button[kind="primary"] {
    background:
        radial-gradient(ellipse at 50% -15%,
            rgba(211,255,225,.68), transparent 65%),
        linear-gradient(155deg,
            #75d99a 0%,
            #43b875 35%,
            #218451 72%,
            #12603a 100%
        ) !important;
    color: #ffffff !important;
    border-color: rgba(190,255,211,.98) !important;
    text-shadow: 0 1px 3px rgba(0,55,27,.5) !important;
    box-shadow:
        inset 0 2px 3px rgba(255,255,255,.68),
        inset 0 -5px 10px rgba(0,67,32,.30),
        0 0 0 1px rgba(65,222,125,.34),
        0 0 17px rgba(48,220,119,.36),
        0 8px 20px rgba(15,105,53,.24) !important;
}

/* Main assessment action: luminous emerald highlight */
section.main .st-key-agro_assess .stButton > button {
    min-height: 62px !important;
    border: 1px solid rgba(191,255,211,.95) !important;
    background:
        radial-gradient(ellipse at 50% -15%,
            rgba(224,255,234,.78), transparent 62%),
        linear-gradient(155deg,
            #58c987 0%,
            #2ba765 42%,
            #147344 100%
        ) !important;
    color: #ffffff !important;
    font-size: 15px !important;
    text-shadow: 0 1px 3px rgba(0,55,27,.48) !important;
    box-shadow:
        inset 0 2px 4px rgba(255,255,255,.72),
        inset 0 -5px 10px rgba(0,65,31,.32),
        0 0 0 1px rgba(67,222,125,.32),
        0 0 19px rgba(48,220,119,.32),
        0 9px 23px rgba(15,105,53,.24) !important;
}

/* Hover and press feedback */
section.main :is(
    [class*="st-key-agro_nav_button_"],
    [class*="st-key-agro_photo_upload_button"],
    [class*="st-key-agro_photo_camera_button"]
) .stButton > button:hover,
section.main .st-key-agro_assess .stButton > button:hover {
    transform: translateY(-3px) !important;
    filter: brightness(1.08) saturate(1.12) !important;
    border-color: #d1ffe0 !important;
    box-shadow:
        inset 0 2px 4px rgba(255,255,255,.85),
        0 0 8px rgba(58,255,143,.50),
        0 0 23px rgba(22,255,119,.30),
        0 12px 25px rgba(0,75,36,.23) !important;
}

section.main :is(
    [class*="st-key-agro_nav_button_"],
    [class*="st-key-agro_photo_upload_button"],
    [class*="st-key-agro_photo_camera_button"]
) .stButton > button:active,
section.main .st-key-agro_assess .stButton > button:active {
    transform: translateY(1px) scale(.985) !important;
    box-shadow:
        inset 0 4px 9px rgba(0,65,31,.25),
        0 0 10px rgba(22,255,119,.25) !important;
}

@media (max-width: 700px) {
    section.main [class*="st-key-agro_nav_button_"] .stButton > button {
        min-height: 70px !important;
        padding: 8px 4px !important;
        font-size: 12px !important;
    }
}


/* AGROBRIDGE_DASHBOARD_IDENTICAL_GLASS_V5 */

/* Exact Dashboard liquid-emerald button design, scoped to AgroBridge */
section.main :is(
    [class*="st-key-agro_nav_button_"],
    [class*="st-key-agro_photo_upload_button"],
    [class*="st-key-agro_photo_camera_button"]
) .stButton > button,
section.main .st-key-agro_assess .stButton > button {
    position: relative !important;
    isolation: isolate !important;
    overflow: hidden !important;
    width: 100% !important;
    min-height: 2.75rem !important;
    padding: 0.25rem 0.75rem !important;

    border: 1px solid rgba(177,255,216,.66) !important;
    border-radius: 15px !important;
    color: #F2FFF8 !important;

    background:
        radial-gradient(120% 100% at 12% 0%,
            rgba(190,255,222,.48), transparent 43%),
        radial-gradient(90% 120% at 100% 100%,
            rgba(0,255,145,.20), transparent 58%),
        linear-gradient(145deg,
            rgba(31,151,99,.76),
            rgba(5,91,60,.79) 48%,
            rgba(3,55,40,.84)) !important;

    -webkit-backdrop-filter: blur(18px) saturate(165%) !important;
    backdrop-filter: blur(18px) saturate(165%) !important;

    box-shadow:
        0 1px 1px rgba(255,255,255,.55) inset,
        0 -1px 2px rgba(0,25,15,.24) inset,
        0 0 0 1px rgba(45,235,144,.17),
        0 5px 12px rgba(0,76,46,.15),
        0 12px 24px rgba(16,112,68,.12),
        0 0 17px rgba(35,230,132,.19) !important;

    font-weight: 700 !important;
    letter-spacing: .08px !important;
    text-shadow: 0 1px 2px rgba(0,30,17,.35) !important;

    transition:
        transform .25s cubic-bezier(.2,.75,.25,1),
        box-shadow .25s ease,
        filter .25s ease !important;
}

/* Exact Dashboard glass reflection */
section.main :is(
    [class*="st-key-agro_nav_button_"],
    [class*="st-key-agro_photo_upload_button"],
    [class*="st-key-agro_photo_camera_button"]
) .stButton > button::before,
section.main .st-key-agro_assess .stButton > button::before {
    content: "" !important;
    position: absolute !important;
    z-index: 0 !important;
    inset: 0 !important;
    pointer-events: none !important;
    border-radius: inherit !important;
    background:
        linear-gradient(112deg,
            rgba(255,255,255,.31) 0%,
            rgba(255,255,255,.12) 17%,
            transparent 39%,
            transparent 72%,
            rgba(167,255,210,.10) 100%),
        linear-gradient(180deg,
            rgba(255,255,255,.17),
            transparent 43%) !important;
    opacity: .95 !important;
}

/* Exact Dashboard inner glass rim */
section.main :is(
    [class*="st-key-agro_nav_button_"],
    [class*="st-key-agro_photo_upload_button"],
    [class*="st-key-agro_photo_camera_button"]
) .stButton > button::after,
section.main .st-key-agro_assess .stButton > button::after {
    content: "" !important;
    position: absolute !important;
    z-index: 0 !important;
    pointer-events: none !important;
    inset: 1px !important;
    border-radius: 13px !important;
    border: 1px solid rgba(220,255,235,.19) !important;
    box-shadow:
        0 1px 2px rgba(255,255,255,.20) inset,
        0 -1px 2px rgba(0,30,18,.12) inset !important;
}

section.main :is(
    [class*="st-key-agro_nav_button_"],
    [class*="st-key-agro_photo_upload_button"],
    [class*="st-key-agro_photo_camera_button"]
) .stButton > button > div,
section.main .st-key-agro_assess .stButton > button > div {
    position: relative !important;
    z-index: 1 !important;
}

/* Exact Dashboard hover effect */
section.main :is(
    [class*="st-key-agro_nav_button_"],
    [class*="st-key-agro_photo_upload_button"],
    [class*="st-key-agro_photo_camera_button"]
) .stButton > button:hover,
section.main .st-key-agro_assess .stButton > button:hover {
    border-color: rgba(202,255,226,.92) !important;
    filter: brightness(1.10) saturate(1.12) !important;
    transform: translateY(-2px) !important;
    box-shadow:
        0 1px 2px rgba(255,255,255,.68) inset,
        0 -1px 2px rgba(0,25,15,.19) inset,
        0 0 0 1px rgba(50,255,155,.28),
        0 7px 16px rgba(0,90,52,.20),
        0 14px 27px rgba(16,130,77,.16),
        0 0 24px rgba(35,245,139,.31) !important;
}

/* Exact Dashboard pressed effect */
section.main :is(
    [class*="st-key-agro_nav_button_"],
    [class*="st-key-agro_photo_upload_button"],
    [class*="st-key-agro_photo_camera_button"]
) .stButton > button:active,
section.main .st-key-agro_assess .stButton > button:active {
    transform: translateY(1px) scale(.99) !important;
    filter: brightness(.97) !important;
    box-shadow:
        0 2px 5px rgba(0,30,18,.20) inset,
        0 0 0 1px rgba(50,255,155,.15),
        0 2px 6px rgba(0,70,42,.12) !important;
}

/* Exact Dashboard keyboard focus treatment */
section.main :is(
    [class*="st-key-agro_nav_button_"],
    [class*="st-key-agro_photo_upload_button"],
    [class*="st-key-agro_photo_camera_button"]
) .stButton > button:focus-visible,
section.main .st-key-agro_assess .stButton > button:focus-visible {
    outline: 3px solid rgba(35,205,123,.30) !important;
    outline-offset: 3px !important;
}

@media (max-width: 700px) {
    section.main :is(
        [class*="st-key-agro_nav_button_"],
        [class*="st-key-agro_photo_upload_button"],
        [class*="st-key-agro_photo_camera_button"]
    ) .stButton > button,
    section.main .st-key-agro_assess .stButton > button {
        min-height: 2.8rem !important;
    }
}

@media (prefers-reduced-motion: reduce) {
    section.main :is(
        [class*="st-key-agro_nav_button_"],
        [class*="st-key-agro_photo_upload_button"],
        [class*="st-key-agro_photo_camera_button"]
    ) .stButton > button,
    section.main .st-key-agro_assess .stButton > button {
        transition: none !important;
    }
}

/* END AGROBRIDGE_DASHBOARD_IDENTICAL_GLASS_V5 */


/* AGROBRIDGE_FINAL_DASHBOARD_GLASS_V6 */

.stMain :is(
    [class*="st-key-agro_nav_button_"],
    [class*="st-key-agro_photo_upload_button"],
    [class*="st-key-agro_photo_camera_button"]
) .stButton > button,
.stMain .st-key-agro_assess .stButton > button {
    position: relative !important;
    isolation: isolate !important;
    overflow: hidden !important;
    min-height: 2.75rem !important;
    border: 1px solid rgba(177,255,216,.66) !important;
    border-radius: 15px !important;
    color: #F2FFF8 !important;

    background:
        radial-gradient(120% 100% at 12% 0%,
            rgba(190,255,222,.48), transparent 43%),
        radial-gradient(90% 120% at 100% 100%,
            rgba(0,255,145,.20), transparent 58%),
        linear-gradient(145deg,
            rgba(31,151,99,.76),
            rgba(5,91,60,.79) 48%,
            rgba(3,55,40,.84)) !important;

    -webkit-backdrop-filter: blur(18px) saturate(165%) !important;
    backdrop-filter: blur(18px) saturate(165%) !important;

    box-shadow:
        0 1px 1px rgba(255,255,255,.55) inset,
        0 -1px 2px rgba(0,25,15,.24) inset,
        0 0 0 1px rgba(45,235,144,.17),
        0 5px 12px rgba(0,76,46,.15),
        0 12px 24px rgba(16,112,68,.12),
        0 0 17px rgba(35,230,132,.19) !important;

    font-weight: 700 !important;
    letter-spacing: .08px !important;
    text-shadow: 0 1px 2px rgba(0,30,17,.35) !important;

    transition:
        transform .25s cubic-bezier(.2,.75,.25,1),
        box-shadow .25s ease,
        filter .25s ease !important;
}

.stMain :is(
    [class*="st-key-agro_nav_button_"],
    [class*="st-key-agro_photo_upload_button"],
    [class*="st-key-agro_photo_camera_button"]
) .stButton > button::before,
.stMain .st-key-agro_assess .stButton > button::before {
    content: "" !important;
    position: absolute !important;
    z-index: 0 !important;
    inset: 0 !important;
    pointer-events: none !important;
    border-radius: inherit !important;
    background:
        linear-gradient(112deg,
            rgba(255,255,255,.31) 0%,
            rgba(255,255,255,.12) 17%,
            transparent 39%,
            transparent 72%,
            rgba(167,255,210,.10) 100%),
        linear-gradient(180deg,
            rgba(255,255,255,.17),
            transparent 43%) !important;
    opacity: .95 !important;
}

.stMain :is(
    [class*="st-key-agro_nav_button_"],
    [class*="st-key-agro_photo_upload_button"],
    [class*="st-key-agro_photo_camera_button"]
) .stButton > button::after,
.stMain .st-key-agro_assess .stButton > button::after {
    content: "" !important;
    position: absolute !important;
    z-index: 0 !important;
    pointer-events: none !important;
    inset: 1px !important;
    border-radius: 13px !important;
    border: 1px solid rgba(220,255,235,.19) !important;
    box-shadow:
        0 1px 2px rgba(255,255,255,.20) inset,
        0 -1px 2px rgba(0,30,18,.12) inset !important;
}

.stMain :is(
    [class*="st-key-agro_nav_button_"],
    [class*="st-key-agro_photo_upload_button"],
    [class*="st-key-agro_photo_camera_button"]
) .stButton > button > div,
.stMain .st-key-agro_assess .stButton > button > div {
    position: relative !important;
    z-index: 1 !important;
}

.stMain :is(
    [class*="st-key-agro_nav_button_"],
    [class*="st-key-agro_photo_upload_button"],
    [class*="st-key-agro_photo_camera_button"]
) .stButton > button:hover,
.stMain .st-key-agro_assess .stButton > button:hover {
    border-color: rgba(202,255,226,.92) !important;
    filter: brightness(1.10) saturate(1.12) !important;
    transform: translateY(-2px) !important;
    box-shadow:
        0 1px 2px rgba(255,255,255,.68) inset,
        0 -1px 2px rgba(0,25,15,.19) inset,
        0 0 0 1px rgba(50,255,155,.28),
        0 7px 16px rgba(0,90,52,.20),
        0 14px 27px rgba(16,130,77,.16),
        0 0 24px rgba(35,245,139,.31) !important;
}

.stMain :is(
    [class*="st-key-agro_nav_button_"],
    [class*="st-key-agro_photo_upload_button"],
    [class*="st-key-agro_photo_camera_button"]
) .stButton > button:active,
.stMain .st-key-agro_assess .stButton > button:active {
    transform: translateY(1px) scale(.99) !important;
    filter: brightness(.97) !important;
    box-shadow:
        0 2px 5px rgba(0,30,18,.20) inset,
        0 0 0 1px rgba(50,255,155,.15),
        0 2px 6px rgba(0,70,42,.12) !important;
}

.stMain :is(
    [class*="st-key-agro_nav_button_"],
    [class*="st-key-agro_photo_upload_button"],
    [class*="st-key-agro_photo_camera_button"]
) .stButton > button:focus-visible,
.stMain .st-key-agro_assess .stButton > button:focus-visible {
    outline: 3px solid rgba(35,205,123,.30) !important;
    outline-offset: 3px !important;
}

@media (max-width: 700px) {
    .stMain :is(
        [class*="st-key-agro_nav_button_"],
        [class*="st-key-agro_photo_upload_button"],
        [class*="st-key-agro_photo_camera_button"]
    ) .stButton > button,
    .stMain .st-key-agro_assess .stButton > button {
        min-height: 2.8rem !important;
    }
}

@media (prefers-reduced-motion: reduce) {
    .stMain :is(
        [class*="st-key-agro_nav_button_"],
        [class*="st-key-agro_photo_upload_button"],
        [class*="st-key-agro_photo_camera_button"]
    ) .stButton > button,
    .stMain .st-key-agro_assess .stButton > button {
        transition: none !important;
    }
}

/* END AGROBRIDGE_FINAL_DASHBOARD_GLASS_V6 */


/* AGROBRIDGE_BUTTON_TEXT_CONTRAST_V1 */

.stMain :is(
    [class*="st-key-agro_nav_button_"],
    [class*="st-key-agro_photo_upload_button"],
    [class*="st-key-agro_photo_camera_button"]
) .stButton > button,
.stMain .st-key-agro_assess .stButton > button {
    color: #F2FFF8 !important;
    -webkit-text-fill-color: #F2FFF8 !important;
}

.stMain :is(
    [class*="st-key-agro_nav_button_"],
    [class*="st-key-agro_photo_upload_button"],
    [class*="st-key-agro_photo_camera_button"]
) .stButton > button *,
.stMain .st-key-agro_assess .stButton > button * {
    color: #F2FFF8 !important;
    -webkit-text-fill-color: #F2FFF8 !important;
    font-weight: 700 !important;
}

/* END AGROBRIDGE_BUTTON_TEXT_CONTRAST_V1 */

</style>
    """, unsafe_allow_html=True)

    st.markdown("""
    <div class="agro-hero">        <div class="agro-eyebrow">SMART AGRICULTURE • PLANT HEALTH</div>        <h1>🌱 AgroBridge</h1>        <p>Helping farmers understand their crops with accessible, AI-assisted plant-health insights and practical crop-care guidance.</p>    </div>
    """, unsafe_allow_html=True)

    st.caption(
        "Agricultural assistance is informational. "
        "AI suggestions are not confirmed diagnoses."
    )

    pending_assessment = st.session_state.get("agro_pending_assessment")

    if pending_assessment:
        st.session_state.agro_assessment_id = pending_assessment["assessment_id"]
        st.session_state.agro_assessment = pending_assessment["report"]
        st.session_state.agro_original_assessment = pending_assessment["report"]
        st.session_state.agro_assessment_image = (
            bytes(pending_assessment["image_data"])
            if pending_assessment.get("image_data") is not None else None
        )
        st.session_state.agro_assessment_mime = pending_assessment.get("image_mime") or "image/jpeg"
        st.session_state.agro_assessment_crop = pending_assessment.get("crop") or ""
        st.session_state.agro_assessment_details = pending_assessment.get("details") or ""

        try:
            st.session_state.agro_assessment_symptoms = json.loads(
                pending_assessment.get("symptoms_json") or "[]"
            )
        except (TypeError, ValueError):
            st.session_state.agro_assessment_symptoms = []

        try:
            st.session_state.agro_chat_history = json.loads(
                pending_assessment.get("chat_json") or "[]"
            )
        except (TypeError, ValueError):
            st.session_state.agro_chat_history = []

        st.session_state.agro_assessment_saved = True
        st.session_state.agro_navigation = "Leaf Analysis"
        del st.session_state["agro_pending_assessment"]

    agro_sections = [
        'Leaf Analysis',
        'Live Plant Scanner',
        'Health Reports',
        'Crop Monitoring',
        'Treatment Guidance',
    ]
    st.session_state.setdefault("agro_navigation", "Leaf Analysis")

    with st.container(key="agro_navigation_buttons"):
        nav_columns = st.columns(5, gap="small")
        for index, (section_name, nav_column) in enumerate(zip(agro_sections, nav_columns)):
            with nav_column:
                if st.button(
                    agro_tr(section_name),
                    key=f"agro_nav_button_{index}",
                    type="primary" if st.session_state.agro_navigation == section_name else "secondary",
                    use_container_width=True,
                ):
                    st.session_state.agro_navigation = section_name
                    st.rerun()

    active_section = st.session_state.agro_navigation

    if active_section == 'Leaf Analysis':
        st.markdown("### " + agro_tr("Plant health assessment"))
        st.caption(agro_tr("Start with a clear leaf photograph, then add crop and symptom details."))
        photo_col, crop_col = st.columns([1.15, 0.85], gap="large")

        with photo_col:
            with st.container(border=True, key="agro_leaf_photo_card"):
                st.markdown("#### " + agro_tr("01 " + chr(183) + " Leaf photograph"))
                st.caption(agro_tr("Add a clear photograph of the affected plant leaf."))
                st.session_state.setdefault(
                    "agro_photo_source", "Upload an existing photo"
                )
                with st.container(key="agro_photo_source_buttons"):
                    upload_col, camera_col = st.columns(2, gap="medium")
                    with upload_col:
                        if st.button(
                            agro_tr("Upload an existing photo"),
                            key="agro_photo_upload_button",
                            type="primary" if st.session_state.agro_photo_source == "Upload an existing photo" else "secondary",
                            use_container_width=True,
                        ):
                            st.session_state.agro_photo_source = "Upload an existing photo"
                            st.rerun()
                    with camera_col:
                        if st.button(
                            agro_tr("Take a photo with camera"),
                            key="agro_photo_camera_button",
                            type="primary" if st.session_state.agro_photo_source == "Take a photo with camera" else "secondary",
                            use_container_width=True,
                        ):
                            st.session_state.agro_photo_source = "Take a photo with camera"
                            st.rerun()

                photo_source = st.session_state.agro_photo_source
                if photo_source == "Upload an existing photo":
                    image_input = st.file_uploader(agro_tr("Upload a leaf photograph"), type=["jpg", "jpeg", "png", "webp", "jfif"], key="agro_leaf_upload")
                else:
                    image_input = st.camera_input(agro_tr("Take a leaf photograph"), key="agro_camera", resolution="1080p")
                if image_input:
                    st.image(image_input, caption="Leaf image for assessment", use_container_width=True)

        with crop_col:
            with st.container(border=True, key="agro_crop_details_card"):
                st.markdown("#### " + agro_tr("02 " + chr(183) + " Crop details"))
                st.caption(agro_tr("Choose the crop or let AgroBridge suggest its identity from the image."))
                crop = st.selectbox(agro_tr("Crop"), ["Select crop", "Tomato", "Potato", "Rice", "Wheat", "Cotton", "Maize", "Chilli", "Auto-identify from image", "Other"], format_func=agro_tr, key="agro_crop")
                st.info(agro_tr("A clear, well-lit photograph helps improve visual observations."))

        with st.container(border=True, key="agro_symptoms_card"):
            st.markdown("#### " + agro_tr("03 " + chr(183) + " Visible symptoms"))
            st.caption(agro_tr("Select all observations that apply. Leave blank if you are unsure."))
            symptoms = st.multiselect(agro_tr("Observed symptoms"), ["Yellowing", "Brown spots", "Dark spots", "White powder-like patches", "Curling leaves", "Wilting", "Dry edges", "Holes in leaves", "Unusual growth", "Other / unsure"], format_func=agro_tr, key="agro_symptoms")

        with st.container(border=True, key="agro_field_notes_card"):
            st.markdown("#### " + agro_tr("04 " + chr(183) + " Additional field observations"))
            st.caption(agro_tr("A little context can help explain what may be happening."))
            additional_details = st.text_area(agro_tr("Additional observations"), placeholder=agro_tr("When did it start? Which leaves are affected? Has the weather been unusually wet or hot?"), key="agro_details")

        if st.button(agro_tr("Generate Observation Assessment"),
                     key="agro_assess", use_container_width=True, type="primary"):
            if crop == "Select crop" or (crop == "Auto-identify from image" and image_input is None):
                st.warning(agro_tr("Please select a crop."))
            elif not symptoms and not additional_details.strip() and image_input is None:
                st.warning(agro_tr("Please describe at least one observation."))
            else:
                prompt = f"""
You are AgroBridge, an educational crop-health assistant.

Crop selection: {crop}
If a photograph is attached, inspect it for plant identity and visible leaf symptoms.
If Auto-identify from image is selected, suggest the most likely plant or crop and explain the visual clues.
Observed symptoms: {", ".join(symptoms) if symptoms else "Not selected"}
Additional observations: {additional_details or "None"}

Provide an educational assessment using this structure:

1. Observation Summary
2. Possible Causes (rank cautiously, do not claim certainty)
3. What information is still missing
4. Low-risk immediate care and observation steps
5. When to contact a local agricultural expert

Assess visible features in the photograph when one is provided.
Give a cautious possible issue, confidence level, and alternative explanations.
If the image is unclear, say that identification is uncertain.
Never present a visual assessment as a confirmed diagnosis.
Do not prescribe pesticide products, dosages, mixtures,
or chemical application instructions.
Use simple, practical language.
Respond in this language: {agro_language}.
"""
                try:
                    with st.spinner(agro_tr("Preparing assessment...")):
                        for attempt in range(3):
                            try:
                                if image_input is not None:
                                    result = gemini_generate(prompt, temperature=0.2, image_bytes=image_input.getvalue(), mime_type=("image/jpeg" if image_input.name.lower().endswith(".jfif") or image_input.type in ("image/jfif", "image/pjpeg") else image_input.type or "image/jpeg"))
                                else:
                                    result = gemini_generate(prompt, temperature=0.2)
                                break
                            except Exception as retry_exc:
                                error_text = str(retry_exc).lower()
                                temporary_error = any(code in error_text for code in ("429", "500", "502", "503", "504", "unavailable", "resource_exhausted"))
                                if not temporary_error or attempt == 2:
                                    raise
                                wait_seconds = 2 * (attempt + 1)
                                st.info(f"Gemini is temporarily busy. Retrying in {wait_seconds} seconds (attempt {attempt + 2} of 3)...")
                                import time
                                time.sleep(wait_seconds)
                    st.session_state.agro_assessment = result
                    st.session_state.agro_original_assessment = result
                    st.session_state.agro_chat_history = []
                    st.session_state.agro_assessment_image = image_input.getvalue() if image_input is not None else None
                    st.session_state.agro_assessment_mime = ("image/jpeg" if image_input.name.lower().endswith(".jfif") or image_input.type in ("image/jfif", "image/pjpeg") else image_input.type or "image/jpeg") if image_input is not None else None
                    st.session_state.agro_assessment_crop = crop
                    st.session_state.agro_assessment_symptoms = list(symptoms)
                    st.session_state.agro_assessment_details = additional_details
                    assessment_id = uuid.uuid4().hex
                    created_at = datetime.now().astimezone().isoformat(timespec="seconds")
                    image_bytes = image_input.getvalue() if image_input is not None else None
                    image_mime = ("image/jpeg" if image_input.name.lower().endswith(".jfif") or image_input.type in ("image/jfif", "image/pjpeg") else image_input.type or "image/jpeg") if image_input is not None else "image/jpeg"

                    st.session_state.agro_assessment_id = assessment_id
                    st.session_state.agro_assessment_saved = False

                    owner_id = student["student_id"] if student is not None else None
                    if owner_id and execute:
                        try:
                            execute(
                                "INSERT INTO agro_assessments (assessment_id, student_id, title, crop, symptoms_json, details, report, image_data, image_mime, chat_json, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                                (
                                    assessment_id,
                                    owner_id,
                                    crop if crop not in ("Select crop", "Other", "Auto-identify from image") else "Plant Assessment",
                                    crop,
                                    json.dumps(list(symptoms), ensure_ascii=False),
                                    additional_details,
                                    result,
                                    image_bytes,
                                    image_mime,
                                    "[]",
                                    created_at,
                                    created_at,
                                ),
                            )
                            st.session_state.agro_assessment_saved = True
                        except Exception as save_exc:
                            st.warning(f"Assessment is available in this session, but could not be saved: {save_exc}")

                except Exception as exc:
                    st.error(f"Assessment failed: {exc}")

        if st.session_state.get("agro_assessment"):
            with st.container(key="agro_assessment_result_card"):
                st.markdown("### 🌿 Plant Health Assessment")
                st.markdown(st.session_state.agro_assessment)

            st.markdown("### 💬 Continue with AgroBridge")
            st.caption("Your plant assessment stays separate. Continue the conversation below.")

            with st.container(key="agro_chat_panel", border=True):
                history = st.session_state.get("agro_chat_history", [])

                if not history:
                    st.markdown("**AgroBridge**")
                    st.caption("I'm here to help you understand your plant observations. What would you like to ask?")

                for chat_item in history:
                    message_text = html.escape(str(chat_item["content"])).replace("\\n", "<br>")
                    if chat_item["role"] == "user":
                        st.markdown(
                            '<div class="agro-chat-row agro-chat-user"><div class="agro-chat-bubble agro-user-bubble"><div class="agro-chat-label">YOU</div>'
                            + message_text + '</div></div>',
                            unsafe_allow_html=True
                        )
                    else:
                        st.markdown(
                            '<div class="agro-chat-row agro-chat-assistant"><div class="agro-chat-bubble agro-assistant-bubble"><div class="agro-chat-label">AGROBRIDGE</div>'
                            + message_text + '</div></div>',
                            unsafe_allow_html=True
                        )

                chat_message = st.chat_input(agro_tr("Message AgroBridge..."), key="agro_chat_input", width=900)

            if chat_message:
                history = st.session_state.setdefault("agro_chat_history", [])
                history.append({"role": "user", "content": chat_message})

                conversation_context = "\\n".join(
                    ("Farmer" if item["role"] == "user" else "AgroBridge") + ": " + item["content"]
                    for item in history
                )

                chat_prompt = (
                    "You are AgroBridge, a helpful conversational educational crop-health assistant. "
                    "Respond in " + str(agro_language) + ". "
                    "Respond naturally and directly to the farmer's latest message. "
                    "Original crop: " + str(st.session_state.get("agro_assessment_crop", "Unknown")) + "\\n"
                    + "Original symptoms: " + ", ".join(st.session_state.get("agro_assessment_symptoms", [])) + "\\n"
                    + "Original field observations: " + str(st.session_state.get("agro_assessment_details", "None")) + "\\n"
                    + "Original assessment: " + str(st.session_state.get("agro_original_assessment", "")) + "\\n"
                    + "Conversation so far:\\n" + conversation_context + "\\n\\n"
                    + "Answer the latest message specifically. Remember earlier messages and avoid repeating questions. "
                    "Be friendly, clear and concise. Treat image-based observations as uncertain. "
                    "Never claim a confirmed diagnosis or predict future disease. "
                    "Never prescribe pesticide products, dosages, mixtures or chemical application instructions."
                )

                try:
                    with st.spinner("AgroBridge is thinking..."):
                        saved_image = st.session_state.get("agro_assessment_image")
                        if saved_image:
                            reply = gemini_generate(
                                chat_prompt,
                                temperature=0.3,
                                image_bytes=saved_image,
                                mime_type=st.session_state.get("agro_assessment_mime") or "image/jpeg"
                            )
                        else:
                            reply = gemini_generate(chat_prompt, temperature=0.3)

                    history.append({"role": "assistant", "content": reply})

                    assessment_id = st.session_state.get("agro_assessment_id")
                    owner_id = student["student_id"] if student is not None else None

                    if (
                        st.session_state.get("agro_assessment_saved")
                        and assessment_id
                        and owner_id
                        and execute
                    ):
                        try:
                            execute(
                                "UPDATE agro_assessments SET chat_json=?, updated_at=? WHERE assessment_id=? AND student_id=?",
                                (
                                    json.dumps(history, ensure_ascii=False),
                                    datetime.now().astimezone().isoformat(timespec="seconds"),
                                    assessment_id,
                                    owner_id,
                                ),
                            )
                        except Exception as save_exc:
                            st.warning(f"Reply received, but chat history could not be saved: {save_exc}")

                    st.rerun()

                except Exception as chat_exc:
                    history.pop()
                    st.error(f"AgroBridge could not respond: {chat_exc}")

    elif active_section == 'Live Plant Scanner':
        render_live_scanner(gemini_generate, agro_tr)

    elif active_section == 'Health Reports':
        st.subheader(agro_tr("Recent Assessments"))
        st.caption(agro_tr("Your saved plant assessments, reports and conversations."))

        if student is None:
            st.info("Sign in to save and revisit your assessments. You can still explore AgroBridge as a guest.")
        elif query_all is None:
            st.warning("Assessment history is temporarily unavailable.")
        else:
            records = query_all(
                "SELECT assessment_id, title, crop, symptoms_json, details, report, image_data, image_mime, chat_json, created_at, updated_at FROM agro_assessments WHERE student_id=? ORDER BY updated_at DESC",
                (student["student_id"],),
            )

            if not records:
                st.info("Your saved assessments will appear here after you complete your first plant assessment.")
            else:
                for saved_record in records:
                    record = dict(saved_record)

                    with st.container(border=True):
                        image_col, details_col, action_col = st.columns([1, 4, 1])

                        with image_col:
                            if record.get("image_data") is not None:
                                st.image(bytes(record["image_data"]), width=100)
                            else:
                                st.markdown("🌿")

                        with details_col:
                            st.markdown("**" + str(record.get("title") or "Plant Assessment") + "**")
                            st.caption(
                                str(record.get("crop") or "Crop not specified")
                                + " · "
                                + str(record.get("created_at") or "").replace("T", " ")
                            )

                        with action_col:
                            if st.button(
                                "Open",
                                key="agro_open_" + record["assessment_id"],
                                use_container_width=True,
                            ):
                                st.session_state.agro_pending_assessment = record
                                st.rerun()

    elif active_section == 'Crop Monitoring':
        st.subheader(agro_tr("Crop Monitoring"))
        st.write(agro_tr("Keep track of crop conditions over time."))
        st.date_input(agro_tr("Observation date"), value=date.today(),
                     key="agro_monitor_date")
        st.selectbox(
            agro_tr("Growth stage"),
            ["Unknown", "Seedling", "Vegetative", "Flowering",
             "Fruiting", "Harvest"],
            key="agro_growth_stage"
        )
        st.text_area(
            agro_tr("Field notes"),
            placeholder="Record weather, soil appearance, irrigation, "
                       "plant growth or changes...",
            key="agro_monitor_notes"
        )
        st.info(agro_tr("Persistent monitoring history is planned for the next phase."))

    elif active_section == 'Treatment Guidance':
        st.subheader(agro_tr("Treatment Guidance"))
        st.write(
            "Explore safe, general crop-care practices "
            "based on your crop and observations."
        )
        st.markdown("""
        - Check whether symptoms are spreading.
        - Avoid unnecessary disturbance of affected plants.
        - Keep notes of recent weather and watering.
        - Avoid applying unknown treatments.
        - Seek advice from a local agriculture expert when symptoms
          are severe or the cause is unclear.
        """)
        st.caption(
            "Specific treatment recommendations require verified, "
            "crop-specific information."
        )
