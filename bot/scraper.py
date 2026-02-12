import requests
from bs4 import BeautifulSoup
import json
import re
from urllib.parse import urljoin


def extract_images_from_url(url: str) -> dict:
    """
    상품 URL에서 이미지들을 추출
    Returns: {
        "thumbnails": [url1, url2, ...],      # 상품 썸네일
        "detail_images": [url1, url2, ...],   # 상세 설명 이미지
        "title": "상품명",
        "error": None
    }
    """
    result = {
        "thumbnails": [],
        "detail_images": [],
        "title": "",
        "error": None
    }

    headers = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }

    try:
        response = requests.get(url, headers=headers, timeout=15)
        response.raise_for_status()
        html = response.text
        soup = BeautifulSoup(html, "html.parser")

        # 지그재그 전용 처리
        if "zigzag.kr" in url:
            thumbnails, detail_images, title = extract_zigzag_from_nextdata(html)
            result["thumbnails"] = thumbnails
            result["detail_images"] = detail_images
            result["title"] = title
        else:
            # 일반 사이트: 기존 방식
            images = extract_general_images(soup, html)
            result["thumbnails"] = images
            result["title"] = extract_title(soup)

    except requests.RequestException as e:
        result["error"] = f"요청 실패: {str(e)}"
    except Exception as e:
        result["error"] = f"파싱 오류: {str(e)}"

    return result


def extract_zigzag_from_nextdata(html: str) -> tuple:
    """지그재그: __NEXT_DATA__에서 이미지 추출"""
    thumbnails = []
    detail_images = []
    title = ""

    # __NEXT_DATA__ 추출
    match = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.+?)</script>', html, re.DOTALL)
    if not match:
        return thumbnails, detail_images, title

    try:
        data = json.loads(match.group(1))
        props = data.get("props", {}).get("pageProps", {})
        product = props.get("product", {})

        # 상품명
        title = product.get("name", "")

        # 1. 썸네일 (product_image_list)
        image_list = product.get("product_image_list", [])
        for img in image_list:
            img_url = img.get("pdp_static_image_url", "")
            if img_url:
                # 쿼리 파라미터 제거
                clean_url = img_url.split("?")[0]
                if clean_url not in thumbnails:
                    thumbnails.append(clean_url)

        # 2. 상세 이미지 (description HTML 내)
        description = product.get("description", "")
        if description:
            detail_images = extract_images_from_html(description)

        # 썸네일에 있는 것은 상세에서 제외
        detail_images = [img for img in detail_images if img not in thumbnails]

    except json.JSONDecodeError:
        pass

    return thumbnails, detail_images, title


def extract_images_from_html(html_content: str) -> list:
    """HTML 문자열에서 이미지 URL 추출"""
    images = []

    # 1. img 태그의 src 속성
    img_pattern = r'<img[^>]+src=["\']([^"\']+)["\']'
    matches = re.findall(img_pattern, html_content, re.IGNORECASE)
    images.extend(matches)

    # 2. data-src 속성 (lazy loading)
    data_src_pattern = r'data-src=["\']([^"\']+)["\']'
    matches = re.findall(data_src_pattern, html_content, re.IGNORECASE)
    images.extend(matches)

    # 3. 지그재그 CDN 패턴
    zigzag_pattern = r'https://cf\.product-image\.s\.zigzag\.kr/original/[^"\'>\s\\]+'
    matches = re.findall(zigzag_pattern, html_content)
    images.extend(matches)

    # 4. Cafe24 이미지 패턴
    cafe24_pattern = r'https://ecimg\.cafe24img\.com/[^"\'>\s\\]+'
    matches = re.findall(cafe24_pattern, html_content)
    images.extend(matches)

    # 정리: 중복 제거, 쿼리 파라미터 제거
    cleaned = []
    for img in images:
        # 이스케이프 문자 처리
        img = img.replace("\\u002F", "/").replace("\\/", "/")
        # 쿼리 파라미터 제거
        clean_url = img.split("?")[0]
        # 유효한 이미지 확장자 확인
        if any(ext in clean_url.lower() for ext in ['.jpg', '.jpeg', '.png', '.gif', '.webp']):
            if clean_url not in cleaned:
                cleaned.append(clean_url)

    return cleaned


def extract_general_images(soup: BeautifulSoup, html: str) -> list:
    """일반 사이트: 이미지 추출"""
    images = []

    # JSON-LD
    scripts = soup.find_all("script", type="application/ld+json")
    for script in scripts:
        try:
            if not script.string:
                continue
            data = json.loads(script.string)
            if isinstance(data, dict):
                if data.get("@type") == "Product" or "Product" in str(data.get("@type", "")):
                    img_data = data.get("image", [])
                    if isinstance(img_data, str):
                        images.append(img_data)
                    elif isinstance(img_data, list):
                        images.extend([i for i in img_data if isinstance(i, str)])
        except json.JSONDecodeError:
            continue

    # Open Graph
    og_images = soup.find_all("meta", property="og:image")
    for tag in og_images:
        content = tag.get("content")
        if content and content not in images:
            images.append(content)

    return list(dict.fromkeys(images))


def extract_title(soup: BeautifulSoup) -> str:
    """상품명 추출"""
    og_title = soup.find("meta", property="og:title")
    if og_title and og_title.get("content"):
        return og_title.get("content")

    title_tag = soup.find("title")
    if title_tag:
        return title_tag.get_text().strip()

    return ""


def download_image(url: str) -> bytes:
    """이미지 URL에서 바이트 데이터 다운로드"""
    headers = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
        "Referer": "https://zigzag.kr/"
    }
    response = requests.get(url, headers=headers, timeout=10)
    response.raise_for_status()
    return response.content


def download_images_parallel(urls: list, max_workers: int = 5) -> list:
    """여러 이미지를 병렬로 다운로드"""
    from concurrent.futures import ThreadPoolExecutor, as_completed

    results = []

    def download_one(url):
        try:
            data = download_image(url)
            filename = get_image_filename(url)
            return {"url": url, "data": data, "name": filename, "error": None}
        except Exception as e:
            return {"url": url, "data": None, "name": None, "error": str(e)}

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {executor.submit(download_one, url): url for url in urls}
        for future in as_completed(futures):
            results.append(future.result())

    return results


def get_image_filename(url: str) -> str:
    """URL에서 파일명 추출"""
    filename = url.split("/")[-1].split("?")[0]
    if not filename or "." not in filename:
        filename = "image.jpg"
    return filename
