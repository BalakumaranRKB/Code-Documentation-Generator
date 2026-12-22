def calculate_fibonacci(n):
    """Calculate the nth Fibonacci number using iteration."""
    if n <= 0:
        return 0
    elif n == 1:
        return 1
    
    a, b = 0, 1
    for _ in range(2, n + 1):
        a, b = b, a + b
    return b

class DataProcessor:
    """A class for processing and analyzing data."""
    
    def __init__(self, data):
        self.data = data
        self.processed = False
    
    def clean_data(self):
        """Remove None values and duplicates from data."""
        self.data = list(set([x for x in self.data if x is not None]))
        self.processed = True
        return self.data
    
    def get_statistics(self):
        """Calculate basic statistics of the data."""
        if not self.processed:
            self.clean_data()
        
        return {
            'count': len(self.data),
            'min': min(self.data) if self.data else None,
            'max': max(self.data) if self.data else None,
            'sum': sum(self.data) if self.data else 0
        }

def main():
    # Test Fibonacci
    print("Fibonacci(10):", calculate_fibonacci(10))
    
    # Test DataProcessor
    processor = DataProcessor([1, 2, 3, None, 2, 4, 5])
    print("Cleaned data:", processor.clean_data())
    print("Statistics:", processor.get_statistics())

if __name__ == "__main__":
    main()
