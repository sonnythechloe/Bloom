// Bloom — Arduino UNO
// Touch D2 / DHT22 D4 / NeoPixel ring D6 / Serial 9600
// Libraries: DHT sensor library, Adafruit Unified Sensor, Adafruit NeoPixel
#include <DHT.h>
#include <Adafruit_NeoPixel.h>

#define PIN_TOUCH 2
#define PIN_DHT   4
#define PIN_PIXEL 6
#define NUM_PIXELS 12

const float HUM_LO = 50, HUM_HI = 85;
const uint8_t TEMP_STOPS = 6;
const float TEMP_LEVELS[TEMP_STOPS] = {25.0f, 26.5f, 27.8f, 28.5f, 29.2f, 30.0f};
const uint8_t BRIGHT_BASE = 145, BRIGHT_MAX = 190;
const bool TOUCH_ACTIVE_HIGH = true;
// Nominal RGB current estimate, not a measurement or a hardware protection circuit.
const float LED_BUDGET_MA = 300.0f;
const uint8_t WARM_RGB[3] = {255, 205, 0};
// Physical touch uses warm yellow; a web ON command selects temperature colors.
// Blue / Periwinkle / Lavender / Warm Ivory / Gold / Rose
const uint8_t TEMP_RGB[TEMP_STOPS][3] = {
  {66, 149, 255}, {120, 100, 255}, {192, 90, 255},
  {255, 213, 138}, {255, 176, 46}, {255, 99, 126}
};

DHT dht(PIN_DHT, DHT22);
Adafruit_NeoPixel ring(NUM_PIXELS, PIN_PIXEL, NEO_GRB + NEO_KHZ800);

bool lampOn = false, lastTouch = false;
bool webColorMode = false;
unsigned long touchCount = 0, tTouch = 0, tDht = 0, tPix = 0;
float temperature = NAN, humidity = NAN, bright = 0;
const float tempBase = TEMP_LEVELS[0];
float colorPos = 0.0f, warmMix = 1.0f;
uint8_t outR = 0, outG = 0, outB = 0;

float tempPosition(float t) {
  if (isnan(t)) return 0.0f;
  float d = t;
  if (d <= TEMP_LEVELS[0]) return 0.0f;
  if (d >= TEMP_LEVELS[TEMP_STOPS - 1]) return 1.0f;
  for (uint8_t i = 0; i < TEMP_STOPS - 1; i++) {
    if (d <= TEMP_LEVELS[i + 1]) {
      float lo = TEMP_LEVELS[i];
      float hi = TEMP_LEVELS[i + 1];
      float f = constrain((d - lo) / (hi - lo), 0.0f, 1.0f);
      return (i + f) / (TEMP_STOPS - 1);
    }
  }
  return 1.0f;
}

void report(bool touching) {
  Serial.print(F("{\"touch\":")); Serial.print(touching ? 1 : 0);
  Serial.print(F(",\"touchCount\":")); Serial.print(touchCount);
  Serial.print(F(",\"lampOn\":")); Serial.print(lampOn ? 1 : 0);
  Serial.print(F(",\"temperature\":")); if (isnan(temperature)) Serial.print(F("null")); else Serial.print(temperature, 1);
  Serial.print(F(",\"humidity\":")); if (isnan(humidity)) Serial.print(F("null")); else Serial.print(humidity, 1);
  Serial.print(F(",\"tempBase\":")); if (isnan(tempBase)) Serial.print(F("null")); else Serial.print(tempBase, 3);
  Serial.print(F(",\"tempColor\":")); Serial.print(tempPosition(temperature), 4);
  Serial.print(F(",\"firmware\":\"BLOOM_RGB_CHECK\""));
  Serial.print(F(",\"lampMode\":\"")); Serial.print(webColorMode ? F("WEB") : F("WARM")); Serial.print(F("\""));
  Serial.print(F(",\"ledRGB\":[")); Serial.print(outR); Serial.print(','); Serial.print(outG); Serial.print(','); Serial.print(outB); Serial.print(']');
  Serial.println(F("}"));
}

void setup() {
  Serial.begin(9600);
  pinMode(PIN_TOUCH, INPUT);
  dht.begin(); ring.begin(); ring.clear(); ring.show();
}

void loop() {
  unsigned long now = millis();

  // Physical touch: toggle once per rising edge.
  bool touching = (digitalRead(PIN_TOUCH) == (TOUCH_ACTIVE_HIGH ? HIGH : LOW));
  if (touching != lastTouch && now - tTouch > 150) {
    tTouch = now;
    lastTouch = touching;
    if (touching) {
      if (!lampOn) { webColorMode = false; warmMix = 1.0f; }
      lampOn = !lampOn;
      touchCount++;
    }
    report(touching);
  }

  // Existing web protocol: O = ON, F = OFF.
  while (Serial.available() > 0) {
    char c = Serial.read();
    if (c == 'O' || c == 'F') {
      if (c == 'O') {
        // Select the sensor-driven palette before lighting up from OFF.
        if (!lampOn) { warmMix = 0.0f; colorPos = tempPosition(temperature); }
        webColorMode = true;
      }
      lampOn = (c == 'O');
      report(touching);
    }
  }

  if (now - tDht >= 2000) {
    tDht = now;
    float h = dht.readHumidity(), t = dht.readTemperature();
    if (!isnan(h)) humidity = h;
    if (!isnan(t)) temperature = t;
    report(touching);
  }

  if (now - tPix >= 20) {
    tPix = now;
    float hT = isnan(humidity) ? 0 : constrain((humidity - HUM_LO) / (HUM_HI - HUM_LO), 0.0f, 1.0f);
    float tT = tempPosition(temperature);
    colorPos += (tT - colorPos) * 0.033f;
    // Warm yellow in physical mode, temperature palette in web mode.
    float wT = webColorMode ? 0.0f : 1.0f;
    warmMix += (wT - warmMix) * 0.033f;
    float target = lampOn ? (webColorMode ? BRIGHT_BASE + hT * (BRIGHT_MAX - BRIGHT_BASE) : BRIGHT_BASE) : 0;
    if (lampOn && webColorMode && hT > 0.05 && hT < 0.9) target *= 0.82 + 0.18 * sin(now / 4000.0 * TWO_PI);
    bright += (target - bright) * 0.10f;
    if (!lampOn && bright < 1.0f) bright = 0;

    float scaled = constrain(colorPos, 0.0f, 1.0f) * (TEMP_STOPS - 1);
    uint8_t idx = min((uint8_t)scaled, (uint8_t)(TEMP_STOPS - 2));
    const uint8_t *a = TEMP_RGB[idx], *b = TEMP_RGB[idx + 1];
    float k = scaled - idx;
    float rgb[3];
    for (uint8_t j = 0; j < 3; j++) {
      float c = a[j] + (b[j] - a[j]) * k;
      rgb[j] = c + (WARM_RGB[j] - c) * warmMix;
    }
    // Apply brightness once to RGB; avoid repeatedly rescaling the pixel buffer.
    float gain = constrain(bright / 255.0f, 0.0f, 1.0f);
    float channelMA = NUM_PIXELS * 20.0f * (rgb[0] + rgb[1] + rgb[2]) / 255.0f;
    // Reserve 1 mA per pixel for idle electronics in this estimate.
    if (channelMA > 0.0f) {
      float limit = (LED_BUDGET_MA - NUM_PIXELS * 1.0f) / channelMA;
      gain = min(gain, max(0.0f, limit));
    }
    uint8_t r = (uint8_t)(rgb[0] * gain), g = (uint8_t)(rgb[1] * gain), bl = (uint8_t)(rgb[2] * gain);
    outR = r; outG = g; outB = bl;
    for (int i = 0; i < NUM_PIXELS; i++) ring.setPixelColor(i, r, g, bl);
    ring.show();
  }
}
