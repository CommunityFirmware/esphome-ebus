#include "vaillant_b51a.h"

#include <cstring>

namespace esphome {
namespace vaillant {

static const uint8_t B51A_SELECTOR_PREFIX = 0x05;
static const uint8_t B51A_REPLY_VALUE_MARKER = 0x08;
static const uint8_t B51A_REPLY_NO_VALUE_MARKER = 0x01;

std::vector<uint8_t> b51a_build_request(uint8_t idx, uint8_t subgroup, uint8_t reg) {
  return {B51A_SELECTOR_PREFIX, idx, subgroup, reg};
}

B51AReply b51a_parse_reply(const std::vector<uint8_t> &data, uint8_t idx) {
  B51AReply reply;
  if (data.size() < 2) {
    return reply;  // empty payload: the selector answered nothing
  }
  if (data[0] != idx) {
    return reply;  // IDX echo mismatch, cannot attribute the value
  }
  if (data[1] == B51A_REPLY_NO_VALUE_MARKER) {
    reply.answered = true;
    reply.has_value = false;
    return reply;
  }
  if (data[1] != B51A_REPLY_VALUE_MARKER || data.size() < 3) {
    return reply;
  }
  reply.answered = true;
  reply.has_value = true;
  reply.value_class = data[2];
  reply.bytes.assign(data.begin() + 3, data.end());
  return reply;
}

float b51a_decode_value(const std::vector<uint8_t> &bytes, B51ACodec codec, float scale) {
  switch (codec) {
    case B51ACodec::F32: {
      if (bytes.size() < 4) {
        return NAN;
      }
      const uint32_t raw = static_cast<uint32_t>(bytes[0]) | (static_cast<uint32_t>(bytes[1]) << 8) |
                           (static_cast<uint32_t>(bytes[2]) << 16) | (static_cast<uint32_t>(bytes[3]) << 24);
      float value;
      memcpy(&value, &raw, sizeof(value));
      return value * scale;
    }
    case B51ACodec::U8:
      return bytes.size() < 1 ? NAN : static_cast<float>(bytes[0]) * scale;
    case B51ACodec::INT8:
      return bytes.size() < 1 ? NAN : static_cast<float>(static_cast<int8_t>(bytes[0])) * scale;
    case B51ACodec::U16: {
      if (bytes.size() < 2) {
        return NAN;
      }
      const uint16_t raw = static_cast<uint16_t>(bytes[0] | (bytes[1] << 8));
      return static_cast<float>(raw) * scale;
    }
    case B51ACodec::INT16: {
      if (bytes.size() < 2) {
        return NAN;
      }
      const int16_t raw = static_cast<int16_t>(bytes[0] | (bytes[1] << 8));
      return static_cast<float>(raw) * scale;
    }
  }
  return NAN;
}

}  // namespace vaillant
}  // namespace esphome
