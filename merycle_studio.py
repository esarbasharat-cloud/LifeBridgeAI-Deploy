import os
import textwrap

import base64

import uuid

from pathlib import Path



import requests

import streamlit as st





def _studio_paths():

    app_dir = Path(__file__).resolve().parent

    output_dir = app_dir / "lifebridge_data" / "merycle_creations"

    output_dir.mkdir(parents=True, exist_ok=True)

    return output_dir





def _generate_image(prompt):

    account_id = os.getenv("CLOUDFLARE_ACCOUNT_ID", "").strip()

    token = os.getenv("CLOUDFLARE_API_TOKEN", "").strip()



    if not account_id or not token:

        raise RuntimeError(

            "Cloudflare credentials are missing. Check the server-side .env configuration."

        )



    model = "@cf/black-forest-labs/flux-1-schnell"

    url = (

        f"https://api.cloudflare.com/client/v4/accounts/"

        f"{account_id}/ai/run/{model}"

    )



    response = requests.post(

        url,

        headers={"Authorization": f"Bearer {token}"},

        json={"prompt": prompt, "steps": 4},

        timeout=180,

    )



    if not response.ok:

        if response.status_code == 429:

            raise RuntimeError(

                "The image service has reached a usage or capacity limit. Please try again later."

            )

        try:

            details = response.json().get("errors", [])

        except ValueError:

            details = []

        raise RuntimeError(

            f"Image service returned HTTP {response.status_code}. {details}"

        )



    if "image/" in response.headers.get("Content-Type", ""):

        image_bytes = response.content

    else:

        try:

            data = response.json()

        except ValueError:

            raise RuntimeError("The image service returned an unexpected response.")



        if data.get("success") is False:

            raise RuntimeError(f"Image generation failed: {data.get('errors', [])}")



        result = data.get("result")

        if isinstance(result, dict):

            image_data = result.get("image")

        elif isinstance(result, str):

            image_data = result

        else:

            image_data = None



        if not image_data:

            raise RuntimeError("The generated image was missing from the response.")



        try:

            image_bytes = base64.b64decode(image_data)

        except Exception:

            raise RuntimeError("The image response could not be decoded.")



    if not image_bytes:

        raise RuntimeError("The image service returned an empty image.")



    return image_bytes





def _save_image(image_bytes):

    output_dir = _studio_paths()

    output_path = output_dir / f"merycle_{uuid.uuid4().hex[:12]}.png"

    output_path.write_bytes(image_bytes)

    return output_path





def render_merycle_studio(language="English"):

    language = language or "English"

    _studio_translations = {
        "Hindi": {
            "Create": "\u092c\u0928\u093e\u090f\u0901",
            "Bring ideas to life": "\u0935\u093f\u091a\u093e\u0930\u094b\u0902 \u0915\u094b \u0938\u093e\u0915\u093e\u0930 \u0915\u0930\u0947\u0902",
            "My Creations": "\u092e\u0947\u0930\u0940 \u0930\u091a\u0928\u093e\u090f\u0901",
            "Your visual collection": "\u0906\u092a\u0915\u093e \u091a\u093f\u0924\u094d\u0930 \u0938\u0902\u0917\u094d\u0930\u0939",
            "Create your next idea": "\u0905\u092a\u0928\u093e \u0905\u0917\u0932\u093e \u0935\u093f\u091a\u093e\u0930 \u092c\u0928\u093e\u090f\u0901",
            "Start with a thought. Give it a visual direction.": "\u090f\u0915 \u0935\u093f\u091a\u093e\u0930 \u0938\u0947 \u0936\u0941\u0930\u0942 \u0915\u0930\u0947\u0902\u0964 \u0909\u0938\u0947 \u0926\u0943\u0936\u094d\u092f \u0930\u0942\u092a \u0926\u0947\u0902\u0964",
            "01 / Choose a direction": "01 / \u090f\u0915 \u0926\u093f\u0936\u093e \u091a\u0941\u0928\u0947\u0902",
            "Explore a starting point": "\u0936\u0941\u0930\u0941\u0906\u0924 \u0915\u0947 \u0932\u093f\u090f \u0935\u093f\u0915\u0932\u094d\u092a \u091a\u0941\u0928\u0947\u0902",
            "Use this starting point": "\u0907\u0938 \u0935\u093f\u0915\u0932\u094d\u092a \u0938\u0947 \u0936\u0941\u0930\u0942 \u0915\u0930\u0947\u0902",
            "02 / Describe your image": "02 / \u0905\u092a\u0928\u0940 \u0924\u0938\u094d\u0935\u0940\u0930 \u0915\u093e \u0935\u0930\u094d\u0923\u0928 \u0915\u0930\u0947\u0902",
            "Your image description": "\u0906\u092a\u0915\u0940 \u0924\u0938\u094d\u0935\u0940\u0930 \u0915\u093e \u0935\u093f\u0935\u0930\u0923",
            "Generate image": "\u0924\u0938\u094d\u0935\u0940\u0930 \u092c\u0928\u093e\u090f\u0901",
            "Your creative process": "\u0906\u092a\u0915\u0940 \u0930\u091a\u0928\u093e\u0924\u094d\u092e\u0915 \u092a\u094d\u0930\u0915\u094d\u0930\u093f\u092f\u093e",
            "Please describe the image you want to create.": "\u0915\u0943\u092a\u092f\u093e \u0905\u092a\u0928\u0940 \u0924\u0938\u094d\u0935\u0940\u0930 \u0915\u093e \u0935\u0930\u094d\u0923\u0928 \u0926\u0947\u0902\u0964",
            "Your image has been created.": "\u0906\u092a\u0915\u0940 \u0924\u0938\u094d\u0935\u0940\u0930 \u092c\u0928 \u0917\u0908 \u0939\u0948\u0964",
            "Your latest creation": "\u0906\u092a\u0915\u0940 \u0928\u0935\u0940\u0928\u0924\u092e \u0930\u091a\u0928\u093e",
            "Download image": "\u0924\u0938\u094d\u0935\u0940\u0930 \u0921\u093e\u0909\u0928\u0932\u094b\u0921 \u0915\u0930\u0947\u0902",
            "Your creative collection": "\u0906\u092a\u0915\u093e \u0930\u091a\u0928\u093e\u0924\u094d\u092e\u0915 \u0938\u0902\u0917\u094d\u0930\u0939",
            "Your collection starts here": "\u0906\u092a\u0915\u093e \u0938\u0902\u0917\u094d\u0930\u0939 \u092f\u0939\u093e\u0901 \u0938\u0947 \u0936\u0941\u0930\u0942 \u0939\u094b\u0924\u093e \u0939\u0948",
            "Download": "\u0921\u093e\u0909\u0928\u0932\u094b\u0921 \u0915\u0930\u0947\u0902",
            "LifeBridgeAI / Creative workspace": "LifeBridgeAI / \u0930\u091a\u0928\u093e\u0924\u094d\u092e\u0915 \u0915\u093e\u0930\u094d\u092f\u0915\u094d\u0937\u0947\u0924\u094d\u0930",
            "Ideas into ": "\u0935\u093f\u091a\u093e\u0930\u094b\u0902 \u0915\u094b ",
            "imagery.": "\u0924\u0938\u094d\u0935\u0940\u0930\u094b\u0902 \u092e\u0947\u0902 \u092c\u0926\u0932\u0947\u0902\u0964",
            "A space to explore your imagination. Describe an idea,": "\u0905\u092a\u0928\u0940 \u0915\u0932\u094d\u092a\u0928\u093e \u0915\u094b \u0906\u0915\u093e\u0930 \u0926\u0947\u0928\u0947 \u0915\u0940 \u091c\u0917\u0939\u0964 \u0905\u092a\u0928\u093e \u0935\u093f\u091a\u093e\u0930 \u092c\u0924\u093e\u090f\u0901,",
            "shape its visual direction, and bring it to life with MeryCle.": "\u0909\u0938\u0915\u093e \u0926\u0943\u0936\u094d\u092f \u0930\u0942\u092a \u0924\u092f \u0915\u0930\u0947\u0902 \u0914\u0930 MeryCle \u0915\u0947 \u0938\u093e\u0925 \u0938\u093e\u0915\u093e\u0930 \u0915\u0930\u0947\u0902\u0964",
            "Your creative process": "\u0906\u092a\u0915\u0940 \u0930\u091a\u0928\u093e\u0924\u094d\u092e\u0915 \u092a\u094d\u0930\u0915\u094d\u0930\u093f\u092f\u093e",
            "A little detail goes a long way.": "\u091b\u094b\u091f\u0940 \u0938\u0940 \u0935\u093f\u0938\u094d\u0924\u093e\u0930 \u092d\u0940 \u092c\u0921\u093c\u093e \u0905\u0902\u0924\u0930 \u0932\u093e \u0938\u0915\u0924\u093e \u0939\u0948\u0964",
            "Futuristic learning space": "\u092d\u0935\u093f\u0937\u094d\u092f \u0915\u093e \u0938\u0940\u0916\u0928\u0947 \u0915\u093e \u0938\u094d\u0925\u093e\u0928",
            "Nature and environment": "\u092a\u094d\u0930\u0915\u0943\u0924\u093f \u0914\u0930 \u092a\u0930\u094d\u092f\u093e\u0935\u0930\u0923",
            "Science and technology": "\u0935\u093f\u091c\u094d\u091e\u093e\u0928 \u0914\u0930 \u0924\u0915\u0928\u0940\u0915",
            "Space and astronomy": "\u0905\u0902\u0924\u0930\u093f\u0915\u094d\u0937 \u0914\u0930 \u0916\u0917\u094b\u0932 \u0935\u093f\u091c\u094d\u091e\u093e\u0928",
            "Start with a blank prompt": "\u0916\u093e\u0932\u0940 \u0935\u0930\u094d\u0923\u0928 \u0938\u0947 \u0936\u0941\u0930\u0942 \u0915\u0930\u0947\u0902",
            "Be descriptive: mention the subject, environment, lighting and visual style.": "\u0935\u093f\u0938\u094d\u0924\u093e\u0930 \u0938\u0947 \u0932\u093f\u0916\u0947\u0902: \u0935\u093f\u0937\u092f, \u0935\u093e\u0924\u093e\u0935\u0930\u0923, \u0930\u094b\u0936\u0928\u0940 \u0914\u0930 \u0936\u0948\u0932\u0940 \u092c\u0924\u093e\u090f\u0901\u0964",
            "FLUX.1 schnell  ?  Images are saved automatically to My Creations": "FLUX.1 schnell  ?  \u0924\u0938\u094d\u0935\u0940\u0930\u0947\u0902 \u0938\u094d\u0935\u0924\u0903 \u092e\u0947\u0930\u0940 \u0930\u091a\u0928\u093e\u0913\u0902 \u092e\u0947\u0902 \u0938\u0939\u0947\u091c\u0940 \u091c\u093e\u0924\u0940 \u0939\u0948\u0902",
            "MeryCle is bringing your idea to life...": "MeryCle \u0906\u092a\u0915\u0947 \u0935\u093f\u091a\u093e\u0930 \u0915\u094b \u0938\u093e\u0915\u093e\u0930 \u0915\u0930 \u0930\u0939\u093e \u0939\u0948...",
            "The image service took too long to respond. Please try again.": "\u0924\u0938\u094d\u0935\u0940\u0930 \u0938\u0947\u0935\u093e \u092e\u0947\u0902 \u0926\u0947\u0930 \u0939\u0941\u0908\u0964 \u0915\u0943\u092a\u092f\u093e \u092b\u093f\u0930 \u0915\u094b\u0936\u093f\u0936 \u0915\u0930\u0947\u0902\u0964",
            "Could not connect to the image service. Check your internet connection.": "\u0924\u0938\u094d\u0935\u0940\u0930 \u0938\u0947\u0935\u093e \u0938\u0947 \u091c\u0941\u0921\u093c \u0928\u0939\u0940\u0902 \u0938\u0915\u0947\u0964 \u0907\u0902\u091f\u0930\u0928\u0947\u091f \u091c\u093e\u0901\u091a\u0947\u0902\u0964",
            "Something unexpected happened while creating the image.": "\u0924\u0938\u094d\u0935\u0940\u0930 \u092c\u0928\u093e\u0924\u0947 \u0938\u092e\u092f \u0905\u092a\u094d\u0930\u0924\u094d\u092f\u093e\u0936\u093f\u0924 \u0938\u092e\u0938\u094d\u092f\u093e \u0906 \u0917\u0908\u0964",
            "Made with MeryCle Studio": "MeryCle Studio \u0938\u0947 \u092c\u0928\u093e\u0908 \u0917\u0908",
            "Every image you create, gathered in one place.": "\u0906\u092a\u0915\u0947 \u092c\u0928\u093e\u090f \u0938\u092d\u0940 \u091a\u093f\u0924\u094d\u0930 \u090f\u0915 \u0939\u0940 \u091c\u0917\u0939\u0964",
            "Your generated images will appear here. Create your first image in the Create tab.": "\u0906\u092a\u0915\u0940 \u092c\u0928\u093e\u0908 \u0917\u0908 \u0924\u0938\u094d\u0935\u0940\u0930\u0947\u0902 \u092f\u0939\u093e\u0901 \u0926\u093f\u0916\u0947\u0902\u0917\u0940\u0964 \u092c\u0928\u093e\u090f\u0901 \u091f\u0948\u092c \u092e\u0947\u0902 \u092a\u0939\u0932\u0940 \u0924\u0938\u094d\u0935\u0940\u0930 \u092c\u0928\u093e\u090f\u0901\u0964",
            "Start with a thought. Give it a visual direction.": "\u090f\u0915 \u0935\u093f\u091a\u093e\u0930 \u0938\u0947 \u0936\u0941\u0930\u0942 \u0915\u0930\u0947\u0902\u0964 \u0909\u0938\u0947 \u090f\u0915 \u0926\u0943\u0936\u094d\u092f \u0930\u0942\u092a \u0926\u0947\u0902\u0964"
        },

        "Punjabi": {
            "Create": "\u0a2c\u0a23\u0a3e\u0a13",
            "My Creations": "\u0a2e\u0a47\u0a30\u0a40\u0a06\u0a02 \u0a30\u0a1a\u0a28\u0a3e\u0a35\u0a3e\u0a02",
            "Generate image": "\u0a24\u0a38\u0a35\u0a40\u0a30 \u0a2c\u0a23\u0a3e\u0a13",
            "Your image description": "\u0a24\u0a38\u0a35\u0a40\u0a30 \u0a26\u0a3e \u0a35\u0a47\u0a30\u0a35\u0a3e",
            "Download image": "\u0a24\u0a38\u0a35\u0a40\u0a30 \u0a21\u0a3e\u0a0a\u0a28\u0a32\u0a4b\u0a21",
            "Your latest creation": "\u0a24\u0a41\u0a39\u0a3e\u0a21\u0a40 \u0a24\u0a3e\u0a1c\u0a3c\u0a3e \u0a30\u0a1a\u0a28\u0a3e",
            "Explore a starting point": "\u0a38\u0a3c\u0a41\u0a30\u0a42\u0a06\u0a24\u0a40 \u0a35\u0a3f\u0a15\u0a32\u0a2a \u0a1a\u0a41\u0a23\u0a4b",
            "Use this starting point": "\u0a07\u0a38 \u0a35\u0a3f\u0a15\u0a32\u0a2a \u0a28\u0a3e\u0a32 \u0a38\u0a3c\u0a41\u0a30\u0a42 \u0a15\u0a30\u0a4b"
        },
        "Persian": {
            "Create": "\u0627\u06cc\u062c\u0627\u062f",
            "My Creations": "\u0622\u0641\u0631\u06cc\u0646\u0634\u200c\u0647\u0627\u06cc \u0645\u0646",
            "Generate image": "\u0627\u06cc\u062c\u0627\u062f \u062a\u0635\u0648\u06cc\u0631",
            "Your image description": "\u062a\u0648\u0635\u06cc\u0641 \u062a\u0635\u0648\u06cc\u0631 \u0634\u0645\u0627",
            "Download image": "\u062f\u0627\u0646\u0644\u0648\u062f \u062a\u0635\u0648\u06cc\u0631",
            "Your latest creation": "\u0622\u062e\u0631\u06cc\u0646 \u0622\u0641\u0631\u06cc\u0646\u0634 \u0634\u0645\u0627",
            "Explore a starting point": "\u06cc\u06a9 \u0646\u0642\u0637\u0647 \u0634\u0631\u0648\u0639 \u0627\u0646\u062a\u062e\u0627\u0628 \u06a9\u0646\u06cc\u062f",
            "Use this starting point": "\u0627\u0632 \u0627\u06cc\u0646 \u0646\u0642\u0637\u0647 \u0634\u0631\u0648\u0639 \u0627\u0633\u062a\u0641\u0627\u062f\u0647 \u06a9\u0646\u06cc\u062f"
        },
        "Russian": {
            "Create": "\u0421\u043e\u0437\u0434\u0430\u0442\u044c",
            "My Creations": "\u041c\u043e\u0438 \u0440\u0430\u0431\u043e\u0442\u044b",
            "Generate image": "\u0421\u043e\u0437\u0434\u0430\u0442\u044c \u0438\u0437\u043e\u0431\u0440\u0430\u0436\u0435\u043d\u0438\u0435",
            "Your image description": "\u041e\u043f\u0438\u0441\u0430\u043d\u0438\u0435 \u0438\u0437\u043e\u0431\u0440\u0430\u0436\u0435\u043d\u0438\u044f",
            "Download image": "\u0421\u043a\u0430\u0447\u0430\u0442\u044c \u0438\u0437\u043e\u0431\u0440\u0430\u0436\u0435\u043d\u0438\u0435",
            "Your latest creation": "\u0412\u0430\u0448\u0430 \u043f\u043e\u0441\u043b\u0435\u0434\u043d\u044f\u044f \u0440\u0430\u0431\u043e\u0442\u0430",
            "Explore a starting point": "\u0412\u044b\u0431\u0435\u0440\u0438\u0442\u0435 \u043e\u0442\u043f\u0440\u0430\u0432\u043d\u0443\u044e \u0442\u043e\u0447\u043a\u0443",
            "Use this starting point": "\u0418\u0441\u043f\u043e\u043b\u044c\u0437\u043e\u0432\u0430\u0442\u044c \u044d\u0442\u0443 \u043e\u0442\u043f\u0440\u0430\u0432\u043d\u0443\u044e \u0442\u043e\u0447\u043a\u0443"
        }

    }

    _studio_translations['Russian'].update({'Bring ideas to life': 'Воплощайте идеи в жизнь', 'Your visual collection': 'Ваша коллекция изображений', 'Create your next idea': 'Создайте следующую идею', 'Start with a thought. Give it a visual direction.': 'Начните с мысли. Придайте ей визуальное направление.', '01 / Choose a direction': '01 / Выберите направление', '02 / Describe your image': '02 / Опишите изображение', 'Be descriptive: mention the subject, environment, lighting and visual style.': 'Опишите объект, окружение, освещение и художественный стиль.', 'Images are saved automatically to My Creations': 'Изображения автоматически сохраняются в разделе «Мои работы»', 'Please describe the image you want to create.': 'Опишите изображение, которое хотите создать.', 'MeryCle is bringing your idea to life...': 'MeryCle воплощает вашу идею...', 'Your image has been created.': 'Ваше изображение создано.', 'The image service took too long to respond. Please try again.': 'Сервис создания изображений отвечает слишком долго. Попробуйте ещё раз.', 'Could not connect to the image service. Check your internet connection.': 'Не удалось подключиться к сервису создания изображений. Проверьте подключение к интернету.', 'Something unexpected happened while creating the image.': 'При создании изображения произошла непредвиденная ошибка.', 'Made with MeryCle Studio': 'Создано в MeryCle Studio', 'Your creative collection': 'Ваша творческая коллекция', 'Every image you create, gathered in one place.': 'Все созданные вами изображения собраны в одном месте.', 'Your collection starts here': 'Ваша коллекция начинается здесь', 'Your generated images will appear here. Create your first image in the Create tab.': 'Созданные изображения появятся здесь. Создайте первое изображение на вкладке «Создать».', 'saved creation(s) · Showing the latest 12': 'сохранённых работ · Показаны последние 12', 'CREATION': 'РАБОТА', 'Download': 'Скачать', 'FLUX.1 schnell  ·  Images are saved automatically to My Creations': 'FLUX.1 schnell  ·  Изображения автоматически сохраняются в разделе «Мои работы»'})

    _studio_translations["Russian"].update({'Start with a blank prompt': 'Начать с пустого описания', 'Futuristic learning space': 'Футуристическое учебное пространство', 'Nature and environment': 'Природа и окружающая среда', 'Science and technology': 'Наука и технологии', 'Space and astronomy': 'Космос и астрономия', 'A peaceful modern library surrounded by nature, soft afternoon sunlight falling through tall glass windows, warm wood, indoor plants and a cinematic composition...': 'Умиротворённая современная библиотека среди природы, мягкий дневной свет через высокие стеклянные окна, тёплое дерево, комнатные растения и кинематографичная композиция...', 'Describe': 'Опишите', 'Add atmosphere, colours and details.': 'Добавьте атмосферу, цвета и детали.', 'Create': 'Создать', 'Generate and save your image.': 'Создайте и сохраните изображение.'})

    def _t(value):
        return _studio_translations.get(language, {}).get(value, value)


    def _studio_html(value):
        for source, translated in sorted(_studio_translations.get(language, {}).items(), key=lambda item: len(item[0]), reverse=True):
            value = value.replace(source, translated)
        return value


    _merycle_html_1 = textwrap.dedent("""

    <style>

    @keyframes mc-enter {

        from { opacity: 0; transform: translateY(12px); }

        to { opacity: 1; transform: translateY(0); }

    }



    .mc-hero {

        position: relative;

        isolation: isolate;

        overflow: hidden;

        display: flex;

        align-items: center;

        justify-content: space-between;

        gap: 30px;

        padding: clamp(28px, 5vw, 52px);

        margin: 4px 0 30px;

        border: 1px solid #DFE8DC;

        border-radius: 27px;

        background:

            radial-gradient(circle at 85% 20%, #DCE9D9 0, transparent 31%),

            linear-gradient(120deg, #F7F9F5, #EDF3EA 65%, #F5F7F1);

        box-shadow: 0 16px 45px rgba(48, 70, 51, .055);

        animation: mc-enter .65s ease both;

    }



    .mc-hero-copy { max-width: 590px; }



    .mc-kicker {

        display: inline-flex;

        align-items: center;

        gap: 8px;

        color: #58745D;

        font-size: 10px;

        font-weight: 800;

        letter-spacing: 2px;

        text-transform: uppercase;

    }



    .mc-kicker:before {

        content: "";

        width: 7px;

        height: 7px;

        border-radius: 50%;

        background: #78977B;

        box-shadow: 0 0 0 4px rgba(120,151,123,.13);

    }



    .mc-title {

        margin: 17px 0 12px;

        color: #26372B;

        font-size: clamp(38px, 5.2vw, 57px);

        line-height: 1.02;

        letter-spacing: -2.8px;

        font-weight: 780;

    }



    .mc-title span { color: #718C78; }



    .mc-description {

        max-width: 490px;

        color: #69766A;

        font-size: 14px;

        line-height: 1.8;

    }



    .mc-hero-art {

        position: relative;

        flex: 0 0 220px;

        height: 190px;

        display: grid;

        place-items: center;

    }



    .mc-orbit {

        position: absolute;

        width: 174px;

        height: 174px;

        border: 1px solid rgba(100,130,104,.23);

        border-radius: 50%;

        transform: rotate(-25deg) scaleX(1.35);

    }



    .mc-orbit:after {

        content: "";

        position: absolute;

        inset: 15px;

        border: 1px solid rgba(100,130,104,.16);

        border-radius: 50%;

    }



    .mc-art-card {

        position: relative;

        z-index: 1;

        width: 142px;

        height: 154px;

        padding: 10px;

        border: 1px solid rgba(255,255,255,.9);

        border-radius: 19px;

        background: rgba(255,255,255,.72);

        box-shadow: 0 15px 38px rgba(54,78,57,.13);

        transform: rotate(5deg);

        backdrop-filter: blur(12px);

    }



    .mc-art-image {

        height: 100%;

        border-radius: 12px;

        background:

            radial-gradient(circle at 67% 30%, #F5E7B8 0 9%, transparent 10%),

            radial-gradient(ellipse at 50% 100%, #72947A 0 24%, transparent 25%),

            radial-gradient(ellipse at 20% 90%, #A8BDA0 0 25%, transparent 26%),

            linear-gradient(150deg, #D9E8D7, #A8C0AA 52%, #78977C);

    }



    .mc-section-title {

        color: #2D4032;

        font-size: 21px;

        font-weight: 760;

        letter-spacing: -.7px;

        margin: 4px 0 4px;

    }



    .mc-section-caption {

        color: #778177;

        font-size: 13px;

        margin-bottom: 19px;

    }



    div[data-testid="stTabs"] {

        margin-top: 26px;

    }



    div[data-testid="stTabs"] [role="tablist"] {

        display: flex;

        width: 100%;

        gap: 9px;

        padding: 9px;

        border: 1px solid #354B3A;

        border-radius: 21px;

        background: #26372B;

        box-shadow: 0 12px 30px rgba(38,55,43,.12);

    }



    div[data-testid="stTabs"] [data-baseweb="tab-highlight"],

    div[data-testid="stTabs"] [data-baseweb="tab-border"] {

        display: none;

    }



    div[data-testid="stTabs"] button[role="tab"] {

        flex: 1 1 0;

        min-height: 91px;

        padding: 17px 22px;

        display: flex;

        flex-direction: column;

        align-items: flex-start;

        justify-content: center;

        gap: 7px;

        border: 1px solid transparent;

        border-radius: 14px;

        background: transparent;

        color: #E7EEE6;

        text-align: left;

        font-size: 15px;

        font-weight: 700;

        transition: background .25s ease, border-color .25s ease;

    }



    div[data-testid="stTabs"] button[role="tab"] p {

        margin: 0;

        line-height: 1.35;

    }



    div[data-testid="stTabs"] button[role="tab"]:nth-of-type(1)::after {

        content: _t("Bring ideas to life");

    }



    div[data-testid="stTabs"] button[role="tab"]:nth-of-type(2)::after {

        content: _t("Your visual collection");

    }



    div[data-testid="stTabs"] button[role="tab"]::after {

        color: #B9C9B9;

        font-size: 11px;

        font-weight: 450;

        letter-spacing: .15px;

    }



    div[data-testid="stTabs"] button[role="tab"]:hover {

        background: #344A39;

        border-color: #465B49;

    }



    div[data-testid="stTabs"] button[role="tab"][aria-selected="true"] {

        color: #FFFFFF;

        background: #718C78;

        border-color: #8DA58F;

        box-shadow: 0 5px 15px rgba(12,25,15,.16);

    }



    div[data-testid="stTabs"] button[role="tab"][aria-selected="true"]::after {

        color: #EDF3EC;

    }



    @media(max-width: 700px) {

        div[data-testid="stTabs"] [role="tablist"] {

            gap: 6px;

            padding: 7px;

        }



        div[data-testid="stTabs"] button[role="tab"] {

            min-height: 82px;

            padding: 13px 11px;

            font-size: 13px;

        }



        div[data-testid="stTabs"] button[role="tab"]::after {

            font-size: 10px;

        }

    }



    div[data-testid="stTextArea"] textarea {

        border: 1px solid #DDE5DA;

        border-radius: 15px;

        background: #FFFFFF;

        color: #2B3C30;

        padding: 15px;

        line-height: 1.7;

        box-shadow: 0 3px 14px rgba(45,65,48,.025);

        transition: border .2s ease, box-shadow .2s ease;

    }



    div[data-testid="stTextArea"] textarea:focus {

        border-color: #91AA91;

        box-shadow: 0 0 0 3px rgba(113,140,120,.11);

    }



    div[data-testid="stSelectbox"] > div > div {

        border-radius: 12px;

        border-color: #DFE6DC;

        background: #FFFFFF;

    }



    div.stButton > button,

    div.stDownloadButton > button {

        border-radius: 12px;

        min-height: 42px;

        font-weight: 650;

        transition: all .2s ease;

    }



    div.stButton > button:hover,

    div.stDownloadButton > button:hover {

        transform: translateY(-1px);

        border-color: #8BA48D;

    }



    div.stButton > button[kind="primary"] {

        min-height: 50px;

        color: white;

        border: 1px solid #58745E;

        border-radius: 13px;

        background: linear-gradient(120deg, #78927A, #506D57);

        box-shadow: 0 7px 18px rgba(72,101,77,.16);

        font-weight: 750;

    }



    div.stButton > button[kind="primary"]:hover {

        background: linear-gradient(120deg, #66836D, #405D47);

        box-shadow: 0 10px 23px rgba(72,101,77,.22);

    }



    .mc-side-panel {

        height: 100%;

        padding: 21px;

        border: 1px solid #E2E9DF;

        border-radius: 19px;

        background: linear-gradient(150deg, #F8FAF6, #EFF4EC);

    }



    .mc-side-label {

        color: #718674;

        font-size: 10px;

        font-weight: 800;

        letter-spacing: 1.7px;

        text-transform: uppercase;

        margin-bottom: 12px;

    }



    .mc-side-heading {

        color: #304235;

        font-size: 19px;

        font-weight: 750;

        line-height: 1.35;

        margin-bottom: 9px;

    }



    .mc-side-copy {

        color: #718073;

        font-size: 12px;

        line-height: 1.7;

    }



    .mc-step {

        display: flex;

        gap: 11px;

        align-items: flex-start;

        padding: 13px 0;

        border-top: 1px solid #E2E9DF;

    }



    .mc-step-number {

        display: grid;

        place-items: center;

        flex: 0 0 27px;

        height: 27px;

        border-radius: 9px;

        color: #54715A;

        background: #DFEADF;

        font-size: 11px;

        font-weight: 800;

    }



    .mc-step-text {

        color: #526456;

        font-size: 12px;

        line-height: 1.6;

    }



    div[data-testid="stImage"] img {

        border-radius: 15px;

        box-shadow: 0 9px 27px rgba(35,54,39,.09);

    }



    @media(max-width: 700px) {

        .mc-hero { padding: 28px 23px; border-radius: 21px; }

        .mc-hero-art { display: none; }

        .mc-title { letter-spacing: -1.8px; }

        div[data-testid="stTabs"] [role="tablist"] { gap: 16px; }

    }



    @media(prefers-reduced-motion: reduce) {

        .mc-hero { animation: none; }

        div.stButton > button,

        div.stDownloadButton > button { transition: none; }

    }


    /* MeryCle navigation visibility and colour correction */
    div[data-testid="stTabs"] button[role="tab"],
    div[data-testid="stTabs"] button[role="tab"] p,
    div[data-testid="stTabs"] button[role="tab"] span {
        color: #F0F5EF !important;
        opacity: 1 !important;
        border-bottom: 0 !important;
    }
    div[data-testid="stTabs"] button[role="tab"]::after {
        color: #D5E2D3 !important;
        opacity: 1 !important;
    }
    div[data-testid="stTabs"] button[role="tab"]:hover {
        background: #405B45 !important;
        border-color: #718C78 !important;
    }
    div[data-testid="stTabs"] button[role="tab"][aria-selected="true"] {
        color: #203528 !important;
        background: #A8C99A !important;
        border: 1px solid #C0D9B5 !important;
        box-shadow: 0 5px 18px rgba(12,25,15,.18) !important;
    }
    div[data-testid="stTabs"] button[role="tab"][aria-selected="true"] p,
    div[data-testid="stTabs"] button[role="tab"][aria-selected="true"] span {
        color: #203528 !important;
        opacity: 1 !important;
    }
    div[data-testid="stTabs"] button[role="tab"][aria-selected="true"]::after {
        color: #344F39 !important;
    }
    div[data-testid="stTabs"] [data-baseweb="tab-highlight"],
    div[data-testid="stTabs"] [data-baseweb="tab-border"] {
        display: none !important;
        background: transparent !important;
    }


/* MERYCLE_STUDIO_LIQUID_EMERALD_GLASS_V1 */

.stMain :is(
    [class*="st-key-merycle_nav_create"],
    [class*="st-key-merycle_nav_gallery"],
    [class*="st-key-merycle_use_preset"],
    [class*="st-key-merycle_generate_image"],
    [class*="st-key-merycle_download_"]
) button {
    position: relative !important;
    isolation: isolate !important;
    overflow: hidden !important;
    min-height: 2.75rem;
    border: 1px solid rgba(177,255,216,.72) !important;
    border-radius: 15px !important;
    color: #F2FFF8 !important;
    -webkit-text-fill-color: #F2FFF8 !important;

    background:
        radial-gradient(120% 100% at 12% 0%,
            rgba(155,255,198,.30), transparent 43%),
        radial-gradient(90% 120% at 100% 100%,
            rgba(0,255,145,.24), transparent 58%),
        linear-gradient(145deg,
            rgba(20,126,79,.94),
            rgba(4,77,51,.97) 48%,
            rgba(2,48,35,.99)) !important;

    -webkit-backdrop-filter: blur(18px) saturate(165%);
    backdrop-filter: blur(18px) saturate(165%);

    box-shadow:
        0 1px 1px rgba(255,255,255,.55) inset,
        0 -1px 2px rgba(0,25,15,.24) inset,
        0 0 0 1px rgba(45,235,144,.17),
        0 5px 12px rgba(0,76,46,.15),
        0 12px 24px rgba(16,112,68,.12),
        0 0 17px rgba(35,230,132,.19) !important;

    font-weight: 700 !important;
    letter-spacing: .08px;
    text-shadow: 0 1px 2px rgba(0,30,17,.35);

    transition:
        transform .25s cubic-bezier(.2,.75,.25,1),
        box-shadow .25s ease,
        filter .25s ease;
}

.stMain :is(
    [class*="st-key-merycle_nav_create"],
    [class*="st-key-merycle_nav_gallery"],
    [class*="st-key-merycle_use_preset"],
    [class*="st-key-merycle_generate_image"],
    [class*="st-key-merycle_download_"]
) button *,
.stMain :is(
    [class*="st-key-merycle_nav_create"],
    [class*="st-key-merycle_nav_gallery"],
    [class*="st-key-merycle_use_preset"],
    [class*="st-key-merycle_generate_image"],
    [class*="st-key-merycle_download_"]
) button p,
.stMain :is(
    [class*="st-key-merycle_nav_create"],
    [class*="st-key-merycle_nav_gallery"],
    [class*="st-key-merycle_use_preset"],
    [class*="st-key-merycle_generate_image"],
    [class*="st-key-merycle_download_"]
) button span {
    color: #F2FFF8 !important;
    -webkit-text-fill-color: #F2FFF8 !important;
}

.stMain :is(
    [class*="st-key-merycle_nav_create"],
    [class*="st-key-merycle_nav_gallery"],
    [class*="st-key-merycle_use_preset"],
    [class*="st-key-merycle_generate_image"],
    [class*="st-key-merycle_download_"]
) button::before {
    content: "";
    position: absolute;
    z-index: 0;
    inset: 0;
    pointer-events: none;
    border-radius: inherit;
    background:
        linear-gradient(112deg,
            rgba(255,255,255,.31) 0%,
            rgba(255,255,255,.12) 17%,
            transparent 39%,
            transparent 72%,
            rgba(167,255,210,.10) 100%),
        linear-gradient(180deg,
            rgba(255,255,255,.17),
            transparent 43%);
    opacity: .95;
}

.stMain :is(
    [class*="st-key-merycle_nav_create"],
    [class*="st-key-merycle_nav_gallery"],
    [class*="st-key-merycle_use_preset"],
    [class*="st-key-merycle_generate_image"],
    [class*="st-key-merycle_download_"]
) button::after {
    content: "";
    position: absolute;
    z-index: 0;
    pointer-events: none;
    inset: 1px;
    border-radius: 13px;
    border: 1px solid rgba(220,255,235,.19);
    box-shadow:
        0 1px 2px rgba(255,255,255,.20) inset,
        0 -1px 2px rgba(0,30,18,.12) inset;
}

.stMain :is(
    [class*="st-key-merycle_nav_create"],
    [class*="st-key-merycle_nav_gallery"],
    [class*="st-key-merycle_use_preset"],
    [class*="st-key-merycle_generate_image"],
    [class*="st-key-merycle_download_"]
) button > div {
    position: relative;
    z-index: 1;
}

.stMain :is(
    [class*="st-key-merycle_nav_create"],
    [class*="st-key-merycle_nav_gallery"],
    [class*="st-key-merycle_use_preset"],
    [class*="st-key-merycle_generate_image"],
    [class*="st-key-merycle_download_"]
) button:hover {
    border-color: rgba(202,255,226,.92) !important;
    filter: brightness(1.10) saturate(1.12);
    transform: translateY(-2px);
    box-shadow:
        0 1px 2px rgba(255,255,255,.68) inset,
        0 -1px 2px rgba(0,25,15,.19) inset,
        0 0 0 1px rgba(50,255,155,.28),
        0 7px 16px rgba(0,90,52,.20),
        0 14px 27px rgba(16,130,77,.16),
        0 0 24px rgba(35,245,139,.31) !important;
}

.stMain :is(
    [class*="st-key-merycle_nav_create"],
    [class*="st-key-merycle_nav_gallery"],
    [class*="st-key-merycle_use_preset"],
    [class*="st-key-merycle_generate_image"],
    [class*="st-key-merycle_download_"]
) button:active {
    transform: translateY(1px) scale(.99);
    filter: brightness(.97);
    box-shadow:
        0 2px 5px rgba(0,30,18,.20) inset,
        0 0 0 1px rgba(50,255,155,.15),
        0 2px 6px rgba(0,70,42,.12) !important;
}

.stMain :is(
    [class*="st-key-merycle_nav_create"],
    [class*="st-key-merycle_nav_gallery"],
    [class*="st-key-merycle_use_preset"],
    [class*="st-key-merycle_generate_image"],
    [class*="st-key-merycle_download_"]
) button:focus-visible {
    outline: 3px solid rgba(35,205,123,.30) !important;
    outline-offset: 3px !important;
}

@media (max-width: 650px) {
    .stMain :is(
    [class*="st-key-merycle_nav_create"],
    [class*="st-key-merycle_nav_gallery"],
    [class*="st-key-merycle_use_preset"],
    [class*="st-key-merycle_generate_image"],
    [class*="st-key-merycle_download_"]
) button {
        min-height: 2.8rem;
    }
}

@media (prefers-reduced-motion: reduce) {
    .stMain :is(
    [class*="st-key-merycle_nav_create"],
    [class*="st-key-merycle_nav_gallery"],
    [class*="st-key-merycle_use_preset"],
    [class*="st-key-merycle_generate_image"],
    [class*="st-key-merycle_download_"]
) button {
        transition: none !important;
    }
}

/* END MERYCLE_STUDIO_LIQUID_EMERALD_GLASS_V1 */

</style>



    <section class="mc-hero">

        <div class="mc-hero-copy">

            <div class="mc-kicker">LifeBridgeAI / Creative workspace</div>

            <div class="mc-title">Ideas into <span>imagery.</span></div>

            <div class="mc-description">

                A space to explore your imagination. Describe an idea,

                shape its visual direction, and bring it to life with MeryCle.

            </div>

        </div>

        <div class="mc-hero-art" aria-hidden="true">

            <div class="mc-orbit"></div>

            <div class="mc-art-card"><div class="mc-art-image"></div></div>

        </div>

    </section>

    """)
    st.html(_studio_html(_merycle_html_1))



    if "merycle_studio_view" not in st.session_state:
        st.session_state.merycle_studio_view = "create"

    nav_create, nav_gallery = st.columns(2, gap="small")

    with nav_create:
        if st.button(
            "✦  " + _t("Create"),
            key="merycle_nav_create",
            type="primary" if st.session_state.merycle_studio_view == "create" else "secondary",
            use_container_width=True,
        ):
            st.session_state.merycle_studio_view = "create"
            st.rerun()
        st.caption(_t("Bring ideas to life"))

    with nav_gallery:
        if st.button(
            "▦  " + _t("My Creations"),
            key="merycle_nav_gallery",
            type="primary" if st.session_state.merycle_studio_view == "gallery" else "secondary",
            use_container_width=True,
        ):
            st.session_state.merycle_studio_view = "gallery"
            st.rerun()
        st.caption(_t("Your visual collection"))




    presets = {

        "Start with a blank prompt": "",

        "Futuristic learning space": "A beautiful futuristic student learning space with elegant architecture, natural lighting, soft sage-green details, minimalist design and cinematic composition. No text.",

        "Nature and environment": "A breathtaking natural landscape with lush green forests, gentle sunlight, atmospheric depth and highly detailed realistic photography. No text.",

        "Science and technology": "A visually striking educational illustration of advanced science and technology, elegant composition, precise details and clean lighting. No text.",

        "Space and astronomy": "A spectacular deep-space scene with distant galaxies, glowing nebulae, stars and cinematic lighting, highly detailed. No text.",

    }



    if st.session_state.merycle_studio_view == "create":

        st.markdown(_studio_html('<div class="mc-section-title">Create your next idea</div><div class="mc-section-caption">Start with a thought. Give it a visual direction.</div>'), unsafe_allow_html=True)



        editor_col, guide_col = st.columns([1.55, .85], gap="large")



        with editor_col:

            with st.container(border=True):

                st.markdown("**" + _t("01 / Choose a direction") + "**")

                preset = st.selectbox(

                    _t("Explore a starting point"),

                    list(presets.keys()),

                    key="merycle_studio_preset",
                    format_func=_t,

                    label_visibility="collapsed",

                )



                if "merycle_studio_prompt" not in st.session_state:

                    st.session_state.merycle_studio_prompt = presets[preset]



                if st.button(_t("Use this starting point"), key="merycle_use_preset"):

                    st.session_state.merycle_studio_prompt = presets[preset]

                    st.rerun()



                st.markdown("**" + _t("02 / Describe your image") + "**")

                prompt = st.text_area(

                    _t("Your image description"),

                    key="merycle_studio_prompt",

                    height=185,

                    max_chars=1800,

                    placeholder=_t('A peaceful modern library surrounded by nature, soft afternoon sunlight falling through tall glass windows, warm wood, indoor plants and a cinematic composition...'),

                    label_visibility="collapsed",

                )



                st.caption(_t("Be descriptive: mention the subject, environment, lighting and visual style."))

                st.markdown("---")

                st.caption(_t('FLUX.1 schnell  ·  Images are saved automatically to My Creations'))



                generate = st.button(

                    "✦  " + _t("Generate image"),

                    type="primary",

                    use_container_width=True,

                    key="merycle_generate_image",

                )



        with guide_col:

            _merycle_html_2 = textwrap.dedent("""

            <div class="mc-side-panel">

                <div class="mc-side-label">Your creative process</div>

                <div class="mc-side-heading">A little detail goes a long way.</div>

                <div class="mc-side-copy">

                    Give MeryCle a clear picture of what you imagine.

                    The more thoughtfully you describe it, the better

                    your creative direction.

                </div>

                <div style="height:20px"></div>

                <div class="mc-step">

                    <div class="mc-step-number">01</div>

                    <div class="mc-step-text"><b>Imagine</b><br>Choose a subject or starting idea.</div>

                </div>

                <div class="mc-step">

                    <div class="mc-step-number">02</div>

                    <div class="mc-step-text"><b>Describe</b><br>Add atmosphere, colours and details.</div>

                </div>

                <div class="mc-step">

                    <div class="mc-step-number">03</div>

                    <div class="mc-step-text"><b>Create</b><br>Generate and save your image.</div>

                </div>

            </div>

            """)
            st.html(_studio_html(_merycle_html_2))



        if generate:

            if not prompt.strip():

                st.warning(_t("Please describe the image you want to create."))

            else:

                try:

                    with st.spinner(_t("MeryCle is bringing your idea to life...")):

                        image_bytes = _generate_image(prompt.strip())

                        saved_path = _save_image(image_bytes)



                    st.session_state.merycle_latest_image = str(saved_path)

                    st.success(_t("Your image has been created."))



                except requests.Timeout:

                    st.error(_t("The image service took too long to respond. Please try again."))

                except requests.RequestException:

                    st.error(_t("Could not connect to the image service. Check your internet connection."))

                except RuntimeError as error:

                    st.error(str(error))

                except Exception as error:

                    print("MERYCLE STUDIO ERROR:", type(error).__name__, str(error), flush=True)

                    st.error(_t("Something unexpected happened while creating the image."))



        latest = st.session_state.get("merycle_latest_image")

        if latest and Path(latest).is_file():

            st.markdown("---")

            st.markdown(_studio_html('<div class="mc-section-title">Your latest creation</div><div class="mc-section-caption">Made with MeryCle Studio</div>'), unsafe_allow_html=True)

            with st.container(border=True):

                st.image(latest, use_container_width=True)

                with open(latest, "rb") as image_file:

                    st.download_button(

                        "↓  " + _t("Download image"),

                        data=image_file.read(),

                        file_name=Path(latest).name,

                        mime="image/png",

                        use_container_width=True,

                        key="merycle_download_latest",

                    )



    else:

        st.markdown(_studio_html('<div class="mc-section-title">Your creative collection</div><div class="mc-section-caption">Every image you create, gathered in one place.</div>'), unsafe_allow_html=True)



        output_dir = _studio_paths()

        saved_images = sorted(

            output_dir.glob("merycle_*.png"),

            key=lambda path: path.stat().st_mtime,

            reverse=True,

        )



        if not saved_images:

            with st.container(border=True):

                st.markdown("### " + _t("Your collection starts here"))

                st.caption(_t("Your generated images will appear here. Create your first image in the Create tab."))

        else:

            st.caption(f"{len(saved_images)} " + _t('saved creation(s) · Showing the latest 12'))



            for start in range(0, min(len(saved_images), 12), 3):

                columns = st.columns(3, gap="medium")

                for index, (column, image_path) in enumerate(zip(columns, saved_images[start:start + 3])):

                    with column:

                        with st.container(border=True):

                            st.image(str(image_path), use_container_width=True)

                            st.caption(_t('CREATION') + f"  ·  {start + index + 1:02d}")

                            with open(image_path, "rb") as image_file:

                                st.download_button(

                                    "↓  " + _t("Download"),

                                    data=image_file.read(),

                                    file_name=image_path.name,

                                    mime="image/png",

                                    key=f"merycle_download_{image_path.stem}",

                                    use_container_width=True,

                                )
