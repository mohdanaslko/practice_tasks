#Task 3: Test Case Writer
#PRD:

#Given a function, write comprehensive test cases. The tool should analyze the function and generate a test checklist covering normal cases, edge cases, and errors.

#Function to Test:

'''function applyDiscount(price, customerType, couponCode) {
  if (price < 0) throw new Error('Invalid price');

  let discount = 0;

  if (customerType === 'vip') {
    discount = 0.15;
  } else if (customerType === 'regular') {
    discount = 0.05;
  }

  if (couponCode === 'SAVE20') {
    discount = Math.max(discount, 0.20);
  } else if (couponCode === 'SAVE10') {
    discount = Math.max(discount, 0.10);
  }

  const finalPrice = price * (1 - discount);
  return Math.round(finalPrice * 100) / 100;
}'''



try:
    def applyDiscount(price, customerType, couponCode):
        if price < 0:
            raise ValueError('Invalid price')

        discount = 0

        if customerType == 'vip':
            discount = 0.15
        elif customerType == 'regular':
            discount = 0.05

        if couponCode == 'SAVE20':
            discount = max(discount, 0.20)
        elif couponCode == 'SAVE10':
            discount = max(discount, 0.10)

        finalPrice = price * (1 - discount)
        return round(finalPrice * 100) / 100
    print(applyDiscount(100, 'vip', 'SAVE10'))
except Exception as e:
    print(e)