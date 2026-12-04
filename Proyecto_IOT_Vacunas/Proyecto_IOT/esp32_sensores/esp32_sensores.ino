// ESP32: sonda DS18B20 + contacto magnético de la puerta
// Manda por USB una línea por segundo que lee lector_serial.py:
//   Temperatura: 4.50 C   |   Puerta: cerrada
//
// Sonda: rojo a 3V3, negro a GND, amarillo (dato) al pin 4,
//        resistencia de 4.7 kΩ entre el dato y 3V3.
// Imán:  un cable al pin 27 y el otro a GND.
// Librerías (Library Manager): OneWire y DallasTemperature.

#include <OneWire.h>
#include <DallasTemperature.h>

#define PIN_SONDA  4
#define PIN_PUERTA 27

OneWire ow(PIN_SONDA);
DallasTemperature sens(&ow);

void setup() {
  Serial.begin(115200);
  sens.begin();
  pinMode(PIN_PUERTA, INPUT_PULLUP);
  Serial.print("Sondas encontradas: ");
  Serial.println(sens.getDeviceCount());
}

void loop() {
  sens.requestTemperatures();
  float t = sens.getTempCByIndex(0);
  bool cerrada = digitalRead(PIN_PUERTA) == LOW;  // si sale al revés: HIGH

  Serial.print("Temperatura: ");
  if (t == DEVICE_DISCONNECTED_C) {
    Serial.print("sonda no encontrada");
  } else {
    Serial.print(t);
    Serial.print(" C");
  }
  Serial.print("   |   Puerta: ");
  Serial.println(cerrada ? "cerrada" : "abierta");

  delay(1000);
}
