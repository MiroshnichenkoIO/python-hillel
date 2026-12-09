def union_sets(set1: set, set2: set) -> set:
    """Повертає об'єднання двох множин."""
    return set1 | set2


def is_subset(set1: set, set2: set) -> bool:
    """Перевіряє, чи є перша множина підмножиною другої."""
    return set1 <= set2


print(union_sets({1, 2, 3}, {3, 4, 5}))
print(union_sets({"a", "b"}, {"b", "c"}))

print(is_subset({1, 2}, {1, 2, 3}))
print(is_subset({1, 5}, {1, 2, 3}))
print(is_subset(set(), {1, 2, 3}))
