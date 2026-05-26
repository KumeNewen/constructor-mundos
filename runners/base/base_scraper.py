class BaseScraper:

    def __init__(self, page):
        self.page = page

    def scroll_full_page(self):
        self.page.evaluate("""
        async () => {
            await new Promise(resolve => {
                let totalHeight = 0;
                let distance = 500;
                let timer = setInterval(() => {
                    window.scrollBy(0, distance);
                    totalHeight += distance;

                    if(totalHeight >= document.body.scrollHeight){
                        clearInterval(timer);
                        resolve();
                    }
                }, 200);
            });
        }
        """)

    def click_next(self, selector):
        try:
            self.page.click(selector)
            self.page.wait_for_timeout(2000)
            return True
        except:
            return False