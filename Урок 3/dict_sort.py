stock = {
    "картопля": 120,
    "морква": 45,
    "буряк": 30,
    "цибуля": 80,
    "часник": 15,
    "капуста": 60,
    "огірок": 25,
    "помідор": 90,
    "перець": 10,
    "кабачок": 55,
}

print("Кіл:", len(stock))

print("\nСортування за значенням (за зростанням):")
for name, amount in sorted(stock.items(), key=lambda item: item[1]):
    print(f"{name:<10} {amount:>4}")

print("\nСортування за значенням (за спаданням):")
for name, amount in sorted(stock.items(), key=lambda item: item[1], reverse=True):
    print(f"{name:<10} {amount:>4}")


