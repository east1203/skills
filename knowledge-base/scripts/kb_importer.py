"""
知识导入脚本 - 支持多种格式
- 网页抓取
- PDF解析
- Word解析
- 图片OCR
- 代码仓库分析
"""
import os
import re
from pathlib import Path
from typing import Dict, Optional
import json

try:
    from html.parser import HTMLParser
except ImportError:
    HTMLParser = None

def extract_text_from_html(html: str) -> str:
    """从HTML提取纯文本"""
    if not HTMLParser:
        # 简单降级处理
        text = re.sub(r'<script.*?</script>', '', html, flags=re.DOTALL)
        text = re.sub(r'<style.*?</style>', '', text, flags=re.DOTALL)
        text = re.sub(r'<[^>]+>', ' ', text)
        text = re.sub(r'\s+', ' ', text)
        return text.strip()
    
    class TextExtractor(HTMLParser):
        def __init__(self):
            super().__init__()
            self.text = []
            self.skip_tags = {'script', 'style', 'noscript'}
            self.current_tag = None
        
        def handle_starttag(self, tag, attrs):
            self.current_tag = tag
        
        def handle_endtag(self, tag):
            self.current_tag = None
        
        def handle_data(self, data):
            if self.current_tag not in self.skip_tags:
                self.text.append(data)
        
        def get_text(self):
            text = ' '.join(self.text)
            text = re.sub(r'\s+', ' ', text)
            return text.strip()
    
    parser = TextExtractor()
    try:
        parser.feed(html)
        return parser.get_text()
    except:
        # 降级处理
        text = re.sub(r'<[^>]+>', ' ', html)
        text = re.sub(r'\s+', ' ', text)
        return text.strip()


def extract_from_pdf(pdf_path: str) -> Dict:
    """从PDF提取文本"""
    try:
        import PyPDF2
        with open(pdf_path, 'rb') as f:
            reader = PyPDF2.PdfReader(f)
            text = ""
            for page in reader.pages:
                text += page.extract_text() + "\n\n"
            return {
                "content": text,
                "pages": len(reader.pages),
                "source": "pdf"
            }
    except ImportError:
        return {
            "content": "[需要安装 PyPDF2: pip install PyPDF2]",
            "pages": 0,
            "source": "pdf"
        }
    except Exception as e:
        return {
            "content": f"[PDF解析失败: {str(e)}]",
            "pages": 0,
            "source": "pdf"
        }


def extract_from_docx(docx_path: str) -> Dict:
    """从Word文档提取文本"""
    try:
        from docx import Document
        doc = Document(docx_path)
        text = ""
        for para in doc.paragraphs:
            text += para.text + "\n"
        return {
            "content": text,
            "paragraphs": len(doc.paragraphs),
            "source": "docx"
        }
    except ImportError:
        return {
            "content": "[需要安装 python-docx: pip install python-docx]",
            "paragraphs": 0,
            "source": "docx"
        }
    except Exception as e:
        return {
            "content": f"[Word解析失败: {str(e)}]",
            "paragraphs": 0,
            "source": "docx"
        }


def extract_from_image(image_path: str) -> Dict:
    """图片OCR识别"""
    try:
        from PIL import Image
        import pytesseract
        
        img = Image.open(image_path)
        text = pytesseract.image_to_string(img, lang='chi_sim+eng')
        
        return {
            "content": text,
            "size": img.size,
            "source": "ocr"
        }
    except ImportError:
        return {
            "content": "[需要安装 pytesseract 和 tesseract-ocr]",
            "size": (0, 0),
            "source": "ocr"
        }
    except Exception as e:
        return {
            "content": f"[OCR失败: {str(e)}]",
            "size": (0, 0),
            "source": "ocr"
        }


def analyze_code_repo(repo_path: str) -> Dict:
    """分析代码仓库结构"""
    path = Path(repo_path)
    
    if not path.exists():
        return {"content": f"[路径不存在: {repo_path}]", "source": "repo"}
    
    # 收集关键文件
    key_files = []
    structure = []
    
    # README
    readme_files = list(path.glob("README*")) + list(path.glob("readme*"))
    for rf in readme_files:
        if rf.suffix in ['.md', '.txt']:
            try:
                with open(rf, 'r', encoding='utf-8') as f:
                    key_files.append({"file": str(rf), "content": f.read()[:2000]})
            except:
                pass
    
    # 项目结构
    for item in list(path.iterdir())[:20]:  # 限制数量
        if item.is_dir() and not item.name.startswith('.'):
            structure.append(f"📁 {item.name}/")
        elif item.is_file():
            structure.append(f"📄 {item.name}")
    
    # 关键配置文件
    config_patterns = ['package.json', 'requirements.txt', 'Cargo.toml', 'go.mod', 'pom.xml', 'build.gradle', '.gitignore', 'Makefile']
    for pattern in config_patterns:
        config_files = list(path.glob(pattern))
        for cf in config_files:
            try:
                with open(cf, 'r', encoding='utf-8') as f:
                    key_files.append({"file": str(cf), "content": f.read()[:500]})
            except:
                pass
    
    content = "# 代码仓库分析\n\n"
    content += f"路径: {repo_path}\n\n"
    content += "## 项目结构\n\n" + "\n".join(structure) + "\n\n"
    
    if key_files:
        content += "## 关键文件内容\n\n"
        for kf in key_files[:5]:
            content += f"### {kf['file']}\n\n```\n{kf['content']}\n```\n\n"
    
    return {
        "content": content,
        "structure": structure,
        "files_analyzed": len(key_files),
        "source": "repo"
    }


def fetch_url(url: str) -> Dict:
    """抓取网页内容"""
    try:
        import urllib.request
        
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        }
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=10) as response:
            html = response.read().decode('utf-8', errors='ignore')
            text = extract_text_from_html(html)
            
            return {
                "content": text[:5000],  # 限制长度
                "url": url,
                "source": "web"
            }
    except Exception as e:
        return {
            "content": f"[网页抓取失败: {str(e)}]",
            "url": url,
            "source": "web"
        }


def main():
    import sys
    
    if len(sys.argv) < 3:
        print("Usage: python kb_importer.py <type> <path_or_url>")
        print("Types: pdf, docx, image, repo, url")
        sys.exit(1)
    
    input_type = sys.argv[1]
    input_path = sys.argv[2]
    
    result = None
    
    if input_type == "pdf":
        result = extract_from_pdf(input_path)
    elif input_type == "docx":
        result = extract_from_docx(input_path)
    elif input_type == "image":
        result = extract_from_image(input_path)
    elif input_type == "repo":
        result = analyze_code_repo(input_path)
    elif input_type == "url":
        result = fetch_url(input_path)
    else:
        print(f"Unknown type: {input_type}")
        sys.exit(1)
    
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
