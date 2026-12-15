class FleetView:
    def choose(self, title, options, *, back="Назад"):
        print(f"\n{title}")
        for number, label in enumerate(options, 1):
            print(f"{number}. {label}")
        print(f"0. {back}")
        return self.ask("Оберіть пункт")

    def ask(self, label):
        return input(f"{label}: ").strip()

    def message(self, text):
        print(text)

    def show_rows(self, headers, rows):
        if not rows:
            print("Записів не знайдено.")
            return
        data = [
            tuple({True: "Так", False: "Ні"}[value] if isinstance(value, bool) else
                  str(value).replace("\r", "\\r").replace("\n", "\\n").replace("\t", "\\t")
                  for value in row)
            for row in rows
        ]
        widths = [max(map(len, column)) for column in zip(headers, *data)]
        print(" | ".join(value.ljust(width) for value, width in zip(headers, widths)).rstrip())
        print("-+-".join("-" * width for width in widths))
        for row in data:
            print(" | ".join(value.ljust(width) for value, width in zip(row, widths)).rstrip())
