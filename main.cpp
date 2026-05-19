#include <iostream>
#include <fstream>
#include <vector>
#include <string>

int main() {
    // 1. Write input.json to simulate asset creation
    std::ofstream out("input.json");
    out << "{\n  \"data\": [" << "13, 54, 49, 75, 69, 23, 33" << "]\n}\n";
    out.close();

    // 2. Perform the pointer arithmetic directly on the vector
    std::vector<int> data = { 13, 54, 49, 75, 69, 23, 33 };
    int size = data.size();
    int* ptr1 = &data[0];
    int* ptr2 = &data[size - 1];

    ptr1 += 2;
    ptr2 -= 1;
    *ptr1 = *ptr1 + *ptr2;
    ptr1++;
    *ptr2 = *ptr2 * 2;
    int result = *ptr1 - *ptr2;

    // 3. Write output to output.txt
    std::ofstream out_res("output.txt");
    out_res << result;
    out_res.close();

    std::cout << result << std::endl;
    return 0;
}