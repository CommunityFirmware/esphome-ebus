// Standalone unit tests for the pure Vaillant B509 selector codec (no ESPHome
// dependencies). Build & run: tests/unit/run_tests.sh

#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <vector>

#include "../../esphome/components/vaillant_heatpump/vaillant_b509.h"

using namespace esphome::vaillant;

static int g_failures = 0;
static int g_checks = 0;

#define CHECK(cond) \
  do { \
    g_checks++; \
    if (!(cond)) { \
      g_failures++; \
      printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #cond); \
    } \
  } while (0)

static bool vec_eq(const std::vector<uint8_t> &a, std::initializer_list<uint8_t> b) {
  return a == std::vector<uint8_t>(b);
}

// Little-endian float32 helper for the payloads captured on the wire.
static std::vector<uint8_t> f32_bytes(float value) {
  uint32_t raw;
  memcpy(&raw, &value, sizeof(raw));
  return {static_cast<uint8_t>(raw & 0xFF), static_cast<uint8_t>((raw >> 8) & 0xFF),
          static_cast<uint8_t>((raw >> 16) & 0xFF), static_cast<uint8_t>((raw >> 24) & 0xFF)};
}

static std::vector<uint8_t> reply(uint8_t reg, uint8_t type, std::vector<uint8_t> value) {
  std::vector<uint8_t> data = {0x02, 0x01, reg, type};
  data.insert(data.end(), value.begin(), value.end());
  return data;
}

static void test_build_request() {
  CHECK(vec_eq(b509_build_request(0x48, 0x0D), {0x54, 0x02, 0x00, 0x48, 0x0D}));
  CHECK(vec_eq(b509_build_request(0xFC, 0x08), {0x54, 0x02, 0x00, 0xFC, 0x08}));
}

static void test_auto_f32() {
  // `02 01 FC 08 <float32>` — flow temperature, the common shape.
  const auto data = reply(0xFC, 0x08, f32_bytes(53.5f));
  const B509Reply parsed = b509_parse_reply(data, 0xFC, 0x08);
  CHECK(parsed.answered);
  CHECK(parsed.kind == B509ValueKind::F32);
  CHECK(std::fabs(parsed.value - 53.5f) < 0.001f);
}

static void test_auto_f32_nan_is_no_value() {
  // A NaN float is how the device says "no value" for an f32 selector.
  const auto data = reply(0xC4, 0x08, f32_bytes(NAN));
  const B509Reply parsed = b509_parse_reply(data, 0xC4, 0x08);
  CHECK(parsed.answered);
  CHECK(parsed.kind == B509ValueKind::F32);
  CHECK(std::isnan(parsed.value));
}

static void test_auto_u8() {
  // `02 01 48 0D 01` — operating state, one value byte (captured 20:24/21:24).
  const B509Reply one = b509_parse_reply(reply(0x48, 0x0D, {0x01}), 0x48, 0x0D);
  CHECK(one.kind == B509ValueKind::U8);
  CHECK(one.value == 1.0f);
  const B509Reply five = b509_parse_reply(reply(0x48, 0x0D, {0x05}), 0x48, 0x0D);
  CHECK(five.kind == B509ValueKind::U8);
  CHECK(five.value == 5.0f);
}

static void test_auto_sees_padded_enum_as_array() {
  // `02 01 53 0D 68 00 FF FF FF FF FF FF FF FF` — the reply captured from the
  // gateway poll. AUTO counts ten value bytes and calls it an opaque array,
  // which is exactly why the enum selectors name their decode explicitly.
  const auto data = reply(0x53, 0x0D, {0x68, 0x00, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF});
  const B509Reply parsed = b509_parse_reply(data, 0x53, 0x0D);
  CHECK(parsed.answered);
  CHECK(parsed.kind == B509ValueKind::BYTES);
}

static void test_explicit_u16_on_padded_enum() {
  const auto data = reply(0x53, 0x0D, {0x68, 0x00, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF});
  const B509Reply parsed = b509_parse_reply(data, 0x53, 0x0D, B509Decode::U16);
  CHECK(parsed.kind == B509ValueKind::U16);
  CHECK(parsed.value == 104.0f);  // 0x0068
  // Second code seen on the wire: 6B 00 = 107.
  const B509Reply other = b509_parse_reply(
      reply(0x53, 0x0D, {0x6B, 0x00, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF}), 0x53, 0x0D,
      B509Decode::U16);
  CHECK(other.value == 107.0f);
}

static void test_explicit_u8_on_padded_enum() {
  // Same override on a one-byte code padded out to the array width.
  const auto data = reply(0x48, 0x0D, {0x05, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF});
  const B509Reply parsed = b509_parse_reply(data, 0x48, 0x0D, B509Decode::U8);
  CHECK(parsed.kind == B509ValueKind::U8);
  CHECK(parsed.value == 5.0f);
  // A four-byte f32 under an explicit U8 decode reads the first byte only, so
  // no selector may declare a decode that contradicts its payload.
  const B509Reply mismatch = b509_parse_reply(reply(0xFC, 0x08, f32_bytes(1.0f)), 0xFC, 0x08, B509Decode::U8);
  CHECK(mismatch.kind == B509ValueKind::U8);
  CHECK(mismatch.value == 0.0f);
}

static void test_explicit_u16_counters() {
  // `02 01 E1 0B 43 00 00 00` — word plus zero padding, not a float.
  const B509Reply parsed = b509_parse_reply(reply(0xE1, 0x0B, {0x43, 0x00, 0x00, 0x00}), 0xE1, 0x0B,
                                           B509Decode::U16);
  CHECK(parsed.kind == B509ValueKind::U16);
  CHECK(parsed.value == 67.0f);
}

static void test_no_value_forms() {
  // Empty echo (NN=4): the selector answered, without a value.
  const B509Reply empty = b509_parse_reply(reply(0x5B, 0x09, {}), 0x5B, 0x09);
  CHECK(empty.answered);
  CHECK(empty.kind == B509ValueKind::NONE);
  // Explicit decodes must not invent a value when the body is shorter than
  // the code they were told to read.
  CHECK(b509_parse_reply(reply(0x48, 0x0D, {}), 0x48, 0x0D, B509Decode::U8).kind == B509ValueKind::NONE);
  CHECK(b509_parse_reply(reply(0xE1, 0x0B, {0x43}), 0xE1, 0x0B, B509Decode::U16).kind ==
        B509ValueKind::NONE);
}

static void test_echo_mismatch() {
  const auto data = reply(0xFC, 0x08, f32_bytes(53.5f));
  // A reply for another register, or under another type byte, cannot be
  // attributed and must not be published.
  CHECK(!b509_parse_reply(data, 0x06, 0x09).answered);
  CHECK(!b509_parse_reply(data, 0xFC, 0x0A).answered);
  // Too short to carry the echo at all.
  CHECK(!b509_parse_reply({0x02, 0x01, 0xFC}, 0xFC, 0x08).answered);
  // Not the `02 01` reply header.
  CHECK(!b509_parse_reply({0x54, 0x02, 0x00, 0xFC, 0x08}, 0xFC, 0x08).answered);
}

int main() {
  test_build_request();
  test_auto_f32();
  test_auto_f32_nan_is_no_value();
  test_auto_u8();
  test_auto_sees_padded_enum_as_array();
  test_explicit_u16_on_padded_enum();
  test_explicit_u8_on_padded_enum();
  test_explicit_u16_counters();
  test_no_value_forms();
  test_echo_mismatch();

  if (g_failures == 0) {
    printf("test_vaillant_b509: %d checks passed\n", g_checks);
    return 0;
  }
  printf("test_vaillant_b509: %d of %d checks FAILED\n", g_failures, g_checks);
  return 1;
}
