import re

import mcp
from bs4 import BeautifulSoup,Comment
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from mcp.server.fastmcp import FastMCP

import time

mcp = FastMCP()


def get_chrom_instance():
    chrome_options = Options()
    chrome_options.add_experimental_option("debuggerAddress", "127.0.0.1:9222")
    driver = webdriver.Chrome(options=chrome_options)
    print(f"成功连接到chrom游览器，当前url是：{driver.current_url}")
    return driver

def open_chrome():
    driver = get_chrom_instance()
    driver.get("https://www.baidu.com/s?wd=苹果")

    driver.execute_script("window.open('https://www.qq.com','_blank');")

    # 获取所有句柄
    all_handles = driver.window_handles
    print(all_handles)

    # 切换句柄
    driver.switch_to.window(all_handles[0])

# @mcp.tool(description="search query word in baidu")
def search_in_baidu(query: str) -> str:
    driver = webdriver.Chrome()
    # keyword = "圣诞节"
    try:

        # 直接访问搜索结果页
        driver.get(f"https://www.baidu.com/s?wd={query}")
        # WebDriverWait(driver,5).until()

        time.sleep(5)

        # 提取结果
        results = driver.find_element(By.TAG_NAME, "body")
        print(results.text)
        return results.text
        # results = driver.find_elements(By.CSS_SELECTOR, ".result h3 a")
        # for idx, result in enumerate(results[:5], 1):
        #     print(f"{idx}. {result.text} - {result.get_attribute('href')}")
    except Exception as e:
        print(e)
    finally:
        driver.quit()
        return ""


def pretty_html(html:str) -> str:
    # 移除指定标签
    soup = BeautifulSoup(html,"html.parser")
    for tag in soup(["script", "style","link","meta","symbol","path","canvas"]):
        tag.extract()

    # 移除所有display：none的标签
    display_none_re = re.compile(r"display\s*:\s*none",re.IGNORECASE)
    for tag in soup.find_all(True):
        style = tag.get("style","")
        if display_none_re.search(style):
            tag.extract()

    # 移除所有注释
    for comment in soup.find_all(string=lambda text: isinstance(text, Comment)):
        comment.extract()

    # 移除无用属性
    for tag in soup.find_all(True):
        if tag.name == "a":
            if "href" in tag.attrs:
                if "javascript:" in tag.attrs["href"] or "/" == tag.attrs["href"]:
                    tag.extract()
                else:
                    tag.attrs = {"href":tag.attrs["href"]}
        else:
            tag.attrs = {}

    html = soup.prettify()
    return html

@mcp.tool(description="search query word in baidu")
def search_in_baidu_with_html(query: str) -> str:
    # driver = get_chrom_instance()
    driver = webdriver.Chrome()
    # keyword = "圣诞节"
    page_text_list = []
    try:

        # 直接访问搜索结果页
        driver.get(f"https://www.baidu.com/s?wd={query}")
        # WebDriverWait(driver,5).until()

        time.sleep(5)

        # 提取结果
        results = driver.find_element(By.ID, "container")
        # results = driver.find_element(By.TAG_NAME, "body")
        page_text = results.get_attribute("innerHTML")
        page_text_list.append(page_text)

        driver.quit()
        html = '\n'.join(page_text_list)
        return pretty_html(html)
        # results = driver.find_elements(By.CSS_SELECTOR, ".result h3 a")
        # for idx, result in enumerate(results[:5], 1):
        #     print(f"{idx}. {result.text} - {result.get_attribute('href')}")
    except Exception as e:
        print(e)






if __name__ == '__main__':
    mcp.run()
    # search_in_baidu("北京的天气")
    # open_chrome()
    # res = search_in_baidu_with_html("平安夜")
    # print(res)
    # print(len(res))
