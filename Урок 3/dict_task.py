def get_amount(pair):
    return pair[1]


stock = {
    "morkva": 45,
    "kartoplya": 120,
    "burjak": 30,
    "cybulya": 80,
    "chasnyk": 15,
    "kapusta": 60,
    "ogirok": 25,
    "pomidor": 90,
    "perets": 10,
    "kabachok": 55,
}


print("Za alfavitom:")
for name, amount in sorted(stock.items()):
    print(name, amount)


print("Za znachennyam:")
for name, amount in sorted(stock.items(), key=get_amount):
    print(name, amount)
