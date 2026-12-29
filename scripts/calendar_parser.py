from html.parser import HTMLParser
import re

class CalendarParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.days = {}
        self.tips = {}
        self.tip = None
        self.text = []

    def handle_starttag(self, tag, attributes):
        a = dict(attributes)
        if tag == "td" and a.get("data-date") and a.get("data-level") is not None and a.get("id"):
            self.days[a["id"]] = (a["data-date"], int(a["data-level"]))
        if tag == "tool-tip" and a.get("for"):
            self.tip, self.text = a["for"], []

    def handle_data(self, data):
        if self.tip:
            self.text.append(data)

    def handle_endtag(self, tag):
        if tag == "tool-tip" and self.tip:
            self.tips[self.tip] = " ".join(self.text).strip()
            self.tip = None

    def activity(self):
        rows = []
        for key, (date, level) in self.days.items():
            text = self.tips.get(key, "")
            match = re.search(r"([\d,]+) contribution", text)
            if match:
                count = int(match.group(1).replace(",", ""))
            elif "No contributions" in text:
                count = 0
            else:
                raise ValueError("GitHub changed its calendar tooltip markup; refusing to replace the existing image.")
            rows.append([date, count, level])
        return sorted(rows)

