ovochi = {
    "морква": 45,
    "картопля": 120,
    "буряк": 30,
    "цибуля": 80,
    "часник": 15,
    "капуста": 60,
    "огірок": 25,
    "помідор": 90,
    "перець": 10,
    "кабачок": 55,
}

print("Словник:")
for k in ovochi:
    print(k, "-", ovochi[k])

print()
print("За алфавітом:")
for k in sorted(ovochi):
    print(k, "-", ovochi[k])

print()
print("За значенням:")
for k, v in sorted(ovochi.items(), key=lambda x: x[1]):
    print(k, "-", v)
