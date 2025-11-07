// MyCompiler.cpp : Defines the exported functions for the DLL application.
//
#include <vector>
#include <string>
#include <sstream>
#include <cctype>
#include <windows.h>

using namespace std;

extern "C" __declspec(dllexport)
const char* AnalyzeText(const char* codeText) {
    static string result;  // يجب أن تكون static للحفاظ على الذاكرة بعد انتهاء الدالة
    stringstream input(codeText);
    stringstream output;
    string line;
    int lineNumber = 1;

    // دالة تحديد الرموز الفاصلة
    auto isDelimiter = [](char ch) {
        string delimiters = "+-*/=(){}[],<>!&|;: \t\n";
        return delimiters.find(ch) != string::npos;
    };

    // دالة تحليل السطر إلى توكنات
    auto tokenizeLine = [&](const string& line) {
        vector<string> tokens;
        string token;
        for (size_t i = 0; i < line.length(); ++i) {
            char c = line[i];
            if (isDelimiter(c)) {
                if (!token.empty()) {
                    tokens.push_back(token);
                    token.clear();
                }
            }
            else if (ispunct(c) && c != '_' && c != '.') {
                if (!token.empty()) {
                    tokens.push_back(token);
                    token.clear();
                }
                if ((c == '>' || c == '<' || c == '=' || c == '!') && i + 1 < line.length() && line[i + 1] == '=') {
                    tokens.push_back(string() + c + line[i + 1]);
                    ++i;
                }
                else {
                    tokens.push_back(string(1, c));
                }
            }
            else {
                token += c;
            }
        }
        if (!token.empty()) tokens.push_back(token);
        return tokens;
    };

    while (getline(input, line)) {
        auto tokens = tokenizeLine(line);
        output << "سطر رقم " << lineNumber++ << ": ";
        for (const auto& token : tokens) {
            output << token << " ";
        }
        output << "\n";
    }

    result = output.str();
    return result.c_str();
}





