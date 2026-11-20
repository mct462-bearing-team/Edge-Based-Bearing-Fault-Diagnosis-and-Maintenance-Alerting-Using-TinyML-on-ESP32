#include <Arduino.h>

// D1 diagnostic only. Select an ESP32 target; Serial Monitor: 115200 baud.
// Measurements are printed by the actual board, never hardcoded.
void printBoardCheck() {
  Serial.println("\nMCT462 Progress 1 board check");
  Serial.println("Team: Michael Hany Shawky / Paula Adel Harby / youssef Gerges Ayad");
  Serial.println("Declared board: ESP32-WROOM-32 38-pin, CH340 USB bridge");
  Serial.printf("Measured chip model: %s\n", ESP.getChipModel());
  Serial.printf("Chip revision: %u\n", ESP.getChipRevision());
  Serial.printf("CPU frequency MHz: %lu\n", (unsigned long)ESP.getCpuFreqMHz());
  Serial.printf("Flash size bytes: %lu\n", (unsigned long)ESP.getFlashChipSize());
  Serial.printf("Free heap bytes: %lu\n", (unsigned long)ESP.getFreeHeap());
  Serial.printf("ESP-IDF version: %s\n", ESP.getSdkVersion());
  Serial.println("End board check");
}

void setup() {
  Serial.begin(115200);
  delay(1500);
  printBoardCheck();
}

void loop() {
  if (Serial.available()) {
    while (Serial.available()) Serial.read();
    printBoardCheck();
  }
  delay(20);
}
