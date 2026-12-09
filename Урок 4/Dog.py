class Dog:  
   def __init__(self, name, age):
      self.name = name
      self.age = age
   def bark(self):
      return "Woof!"
   def get_info(self):
      return f"{self.name} is {self.age} years old."
   
dogBuddy = Dog("Buddy", 3)
dogBob = Dog("Bob", 7)


print(type(dogBuddy))  # Output: <class '__main__.Dog'> type(dogBuddy)

print(dogBuddy.bark())  # Output: Woof!   
print(dogBob.bark())  # Output: Woof!   
print(dogBuddy.get_info())
print(dogBob.get_info())

class Cat:
   def __init__(self, name, color):
      self.name = name
      self.color = color
      
   def meow(self):
      return "Meow!"
   def get_info(self):
      return f"{self.name} is {self.color} color."
   
cat = Cat("Tom", "black")
print(cat.meow())  # Output: Meow!   
print(cat.get_info())
