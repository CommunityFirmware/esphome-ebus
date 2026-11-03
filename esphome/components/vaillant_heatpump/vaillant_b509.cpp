#include "vaillant_b509.h"

#include <cstring>

namespace esphome {
namespace vaillant {

static const uint8_t B509_SELECTOR_PREFIX = 0x54;
static const uint8_t B509_SELECTOR_SUB = 0x02;
static const uint8_t B509_SELECTOR_RESERVED = 0x00;
static const uint8_t B509_REPLY_HEADER_0 = 0x02;
static const uint8_t B509_REPLY_HEADER_1 = 0x01;
static const size_t B509_HEADER_BYTES = 4;  // 02 01 REG TYPE

std::vector<uint8_t> b509_build_request(uint8_t reg, uint8_t type) {
  return {B509_SELECTOR_PREFIX, B509_SELECTOR_SUB, B509_SELECTOR_RESERVED, reg, type};
}

static float decode_f32_le(const uint8_t *bytes) {
  const uint32_t raw = static_cast<uint32_t>(bytes[0]) | (static_cast<uint32_t>(bytes[1]) << 8) |
                       (static_cast<uint32_t>(bytes[2]) << 16) | (static_cast<uint32_t>(bytes[3]) << 24);
  float value;
  memcpy(&value, &raw, sizeof(value));
  return value;
}

B509Reply b509_parse_reply(const std::vector<uint8_t> &data, uint8_t reg, uint8_t type, B509Decode decode) {
  B509Reply reply;
  if (data.size() < B509_HEADER_BYTES) {
    return reply;
  }
  if (data[0] != B509_REPLY_HEADER_0 || data[1] != B509_REPLY_HEADER_1) {
    return reply;
  }
  // The reply echoes register and type; a mismatch means we cannot attribute
  // the value to this register.
  if (data[2] != reg || data[3] != type) {
    return reply;
  }
  reply.answered = true;
  reply.bytes.assign(data.begin() + B509_HEADER_BYTES, data.end());

  if (decode == B509Decode::U8) {
    if (!reply.bytes.empty()) {
      reply.kind = B509ValueKind::U8;
      reply.value = static_cast<float>(reply.bytes[0]);
    } else {
      reply.kind = B509ValueKind::NONE;
    }
    return reply;
  }

  if (decode == B509Decode::U16) {
    if (reply.bytes.size() >= 2) {
      reply.kind = B509ValueKind::U16;
      reply.value = static_cast<float>(reply.bytes[0] | (reply.bytes[1] << 8));
    } else {
      reply.kind = B509ValueKind::NONE;
    }
    return reply;
  }

  switch (reply.bytes.size()) {
    case 0:
      reply.kind = B509ValueKind::NONE;
      break;
    case 4:
      reply.kind = B509ValueKind::F32;
      reply.value = decode_f32_le(reply.bytes.data());  // NaN = device has no value
      break;
    case 1:
      reply.kind = B509ValueKind::U8;
      reply.value = static_cast<float>(reply.bytes[0]);
      break;
    case 2:
      reply.kind = B509ValueKind::U16;
      reply.value = static_cast<float>(reply.bytes[0] | (reply.bytes[1] << 8));
      break;
    default:
      reply.kind = B509ValueKind::BYTES;
      break;
  }
  return reply;
}

}  // namespace vaillant
}  // namespace esphome
