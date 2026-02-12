import anthropic
import openai
import base64
from pathlib import Path
from PIL import Image
import io


MAX_IMAGE_SIZE = 2 * 1024 * 1024  # 2MB (충분한 여유)
MAX_DIMENSION = 4000  # 단일 이미지 픽셀 제한
MAX_DIMENSION_MULTI = 1999  # 다중 이미지 픽셀 제한 (Claude API 2000px 제한)
BATCH_SIZE = 5  # 배치당 최대 이미지 수


def compress_image(image_bytes: bytes, max_size: int = MAX_IMAGE_SIZE, max_dimension: int = MAX_DIMENSION) -> bytes:
    """이미지를 최대 크기/픽셀 이하로 압축"""
    img = Image.open(io.BytesIO(image_bytes))

    # RGBA -> RGB 변환 (JPEG 저장 위해)
    if img.mode in ('RGBA', 'P'):
        img = img.convert('RGB')

    width, height = img.size

    # 1. 픽셀 크기 제한
    if width > max_dimension or height > max_dimension:
        ratio = min(max_dimension / width, max_dimension / height)
        new_width = int(width * ratio)
        new_height = int(height * ratio)
        img = img.resize((new_width, new_height), Image.Resampling.LANCZOS)

    # 2. 파일 크기 줄이기 - 더 공격적으로
    quality = 80
    buffer = io.BytesIO()
    img.save(buffer, format='JPEG', quality=quality, optimize=True)
    compressed = buffer.getvalue()

    # 아직 크면 품질 더 낮추기
    while len(compressed) > max_size and quality > 20:
        quality -= 10
        buffer = io.BytesIO()
        img.save(buffer, format='JPEG', quality=quality, optimize=True)
        compressed = buffer.getvalue()

    # 그래도 크면 추가 리사이즈
    while len(compressed) > max_size and img.width > 600:
        new_width = int(img.width * 0.7)
        new_height = int(img.height * 0.7)
        img = img.resize((new_width, new_height), Image.Resampling.LANCZOS)

        buffer = io.BytesIO()
        img.save(buffer, format='JPEG', quality=50, optimize=True)
        compressed = buffer.getvalue()

    return compressed


def encode_image(image_path: str) -> tuple[str, str]:
    """이미지를 base64로 인코딩"""
    path = Path(image_path)
    suffix = path.suffix.lower()

    media_type_map = {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".gif": "image/gif",
        ".webp": "image/webp",
    }

    media_type = media_type_map.get(suffix, "image/jpeg")

    with open(path, "rb") as f:
        image_data = base64.standard_b64encode(f.read()).decode("utf-8")

    return image_data, media_type


def encode_image_bytes(image_bytes: bytes, file_name: str, is_multi_image: bool = False) -> tuple[str, str]:
    """바이트 데이터를 base64로 인코딩 (필요시 압축)

    Args:
        is_multi_image: True면 다중 이미지 요청용 (2000px 제한 적용)
    """
    max_dim = MAX_DIMENSION_MULTI if is_multi_image else MAX_DIMENSION

    # 픽셀 크기 확인
    try:
        img = Image.open(io.BytesIO(image_bytes))
        width, height = img.size
        needs_compress = (
            len(image_bytes) > MAX_IMAGE_SIZE or
            width > max_dim or
            height > max_dim
        )
    except:
        needs_compress = len(image_bytes) > MAX_IMAGE_SIZE

    if needs_compress:
        image_bytes = compress_image(image_bytes, max_dimension=max_dim)
        media_type = "image/jpeg"
    else:
        suffix = Path(file_name).suffix.lower()
        media_type_map = {
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
            ".png": "image/png",
            ".gif": "image/gif",
            ".webp": "image/webp",
        }
        media_type = media_type_map.get(suffix, "image/jpeg")

    image_data = base64.standard_b64encode(image_bytes).decode("utf-8")

    return image_data, media_type


def call_claude_with_image(
    api_key: str,
    prompt: str,
    image_data: str,
    media_type: str,
    model: str = "claude-opus-4-20250514"
) -> str:
    """Claude API 호출 (단일 이미지 + 프롬프트)"""
    client = anthropic.Anthropic(api_key=api_key)

    message = client.messages.create(
        model=model,
        max_tokens=4096,
        messages=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "image",
                        "source": {
                            "type": "base64",
                            "media_type": media_type,
                            "data": image_data,
                        },
                    },
                    {
                        "type": "text",
                        "text": prompt
                    }
                ],
            }
        ],
    )

    return message.content[0].text


def call_claude_with_images(
    api_key: str,
    prompt: str,
    images: list,  # [{"data": base64_str, "media_type": str}, ...]
    model: str = "claude-opus-4-20250514"
) -> str:
    """Claude API 호출 (여러 이미지 + 프롬프트)

    이미지가 BATCH_SIZE를 초과하면 배치로 나눠서 처리 후 결과 병합
    """
    client = anthropic.Anthropic(api_key=api_key)

    # 배치 처리가 필요한 경우
    if len(images) > BATCH_SIZE:
        results = []
        for batch_idx in range(0, len(images), BATCH_SIZE):
            batch_images = images[batch_idx:batch_idx + BATCH_SIZE]
            batch_start = batch_idx + 1
            batch_end = min(batch_idx + BATCH_SIZE, len(images))

            # 배치용 프롬프트 (이미지 번호 명시)
            batch_prompt = f"[이미지 {batch_start}~{batch_end}번 / 전체 {len(images)}개]\n\n{prompt}"

            content = []
            for img in batch_images:
                content.append({
                    "type": "image",
                    "source": {
                        "type": "base64",
                        "media_type": img["media_type"],
                        "data": img["data"],
                    },
                })
            content.append({"type": "text", "text": batch_prompt})

            message = client.messages.create(
                model=model,
                max_tokens=4096,
                messages=[{"role": "user", "content": content}],
            )
            results.append(f"--- 이미지 {batch_start}~{batch_end}번 분석 결과 ---\n{message.content[0].text}")

        return "\n\n".join(results)

    # 일반 처리 (BATCH_SIZE 이하)
    content = []
    for img in images:
        content.append({
            "type": "image",
            "source": {
                "type": "base64",
                "media_type": img["media_type"],
                "data": img["data"],
            },
        })

    content.append({
        "type": "text",
        "text": prompt
    })

    message = client.messages.create(
        model=model,
        max_tokens=4096,
        messages=[
            {
                "role": "user",
                "content": content,
            }
        ],
    )

    return message.content[0].text


def call_claude_text_only(
    api_key: str,
    prompt: str,
    model: str = "claude-opus-4-20250514"
) -> str:
    """Claude API 호출 (텍스트만)"""
    client = anthropic.Anthropic(api_key=api_key)

    message = client.messages.create(
        model=model,
        max_tokens=4096,
        messages=[
            {
                "role": "user",
                "content": prompt
            }
        ],
    )

    return message.content[0].text


# ========== OpenAI API 함수들 ==========

def call_openai_with_image(
    api_key: str,
    prompt: str,
    image_data: str,
    media_type: str,
    model: str = "gpt-4o"
) -> str:
    """OpenAI API 호출 (단일 이미지 + 프롬프트)"""
    client = openai.OpenAI(api_key=api_key)

    response = client.chat.completions.create(
        model=model,
        max_tokens=4096,
        messages=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:{media_type};base64,{image_data}"
                        }
                    },
                    {
                        "type": "text",
                        "text": prompt
                    }
                ],
            }
        ],
    )

    return response.choices[0].message.content


def call_openai_with_images(
    api_key: str,
    prompt: str,
    images: list,  # [{"data": base64_str, "media_type": str}, ...]
    model: str = "gpt-4o"
) -> str:
    """OpenAI API 호출 (여러 이미지 + 프롬프트)

    이미지가 BATCH_SIZE를 초과하면 배치로 나눠서 처리 후 결과 병합
    """
    client = openai.OpenAI(api_key=api_key)

    # 배치 처리가 필요한 경우
    if len(images) > BATCH_SIZE:
        results = []
        for batch_idx in range(0, len(images), BATCH_SIZE):
            batch_images = images[batch_idx:batch_idx + BATCH_SIZE]
            batch_start = batch_idx + 1
            batch_end = min(batch_idx + BATCH_SIZE, len(images))

            batch_prompt = f"[이미지 {batch_start}~{batch_end}번 / 전체 {len(images)}개]\n\n{prompt}"

            content = []
            for img in batch_images:
                content.append({
                    "type": "image_url",
                    "image_url": {
                        "url": f"data:{img['media_type']};base64,{img['data']}"
                    }
                })
            content.append({"type": "text", "text": batch_prompt})

            response = client.chat.completions.create(
                model=model,
                max_tokens=4096,
                messages=[{"role": "user", "content": content}],
            )
            results.append(f"--- 이미지 {batch_start}~{batch_end}번 분석 결과 ---\n{response.choices[0].message.content}")

        return "\n\n".join(results)

    # 일반 처리 (BATCH_SIZE 이하)
    content = []
    for img in images:
        content.append({
            "type": "image_url",
            "image_url": {
                "url": f"data:{img['media_type']};base64,{img['data']}"
            }
        })

    content.append({
        "type": "text",
        "text": prompt
    })

    response = client.chat.completions.create(
        model=model,
        max_tokens=4096,
        messages=[
            {
                "role": "user",
                "content": content,
            }
        ],
    )

    return response.choices[0].message.content


def call_openai_text_only(
    api_key: str,
    prompt: str,
    model: str = "gpt-4o"
) -> str:
    """OpenAI API 호출 (텍스트만)"""
    client = openai.OpenAI(api_key=api_key)

    response = client.chat.completions.create(
        model=model,
        max_tokens=4096,
        messages=[
            {
                "role": "user",
                "content": prompt
            }
        ],
    )

    return response.choices[0].message.content
