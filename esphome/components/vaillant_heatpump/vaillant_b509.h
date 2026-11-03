#pragma once

// Vaillant B509 heat-pump register selectors (PB=0xB5 SB=0x09).
//
// Request:  54 02 00 <REG> <TYPE>              (5-byte selector)
// Reply:    02 01 <REG> <TYPE> <value bytes>   (echo + value)
//
// The value width is a property of the register, not of the TYPE byte: the
// same TYPE byte carries a float32 for one register and a single byte for
// another. The parser therefore classifies on the reply length:
//
//   4 value bytes  -> IEEE 754 float32 little-endian (NaN = no value)
//   1 value byte   -> uint8
//   2 value bytes  -> uint16 little-endian
//   other          -> raw byte array (10 bytes, FF-padded, means "no entries")
//
// Reference: https://github.com/Project-Helianthus/helianthus-docs-ebus
//            protocols/vaillant/ebus-vaillant-B509-heatpump-register-map.md

#include <cmath>
#include <cstdint>
#include <vector>

namespace esphome {
namespace vaillant {

enum class B509ValueKind : uint8_t {
  NONE,   // reply carried the echo only, no value bytes
  F32,    // 4 value bytes, IEEE 754 little-endian
  U8,     // 1 value byte
  U16,    // 2 value bytes, little-endian
  BYTES,  // opaque array (10 bytes in observed replies)
};

struct B509Reply {
  bool answered{false};          // reply arrived and the REG/TYPE echo matched
  B509ValueKind kind{B509ValueKind::NONE};
  float value{NAN};              // scalar value for F32/U8/U16
  std::vector<uint8_t> bytes;    // raw value bytes in every case
};

// Build the 5-byte `54 02 00 <REG> <TYPE>` request payload.
std::vector<uint8_t> b509_build_request(uint8_t reg, uint8_t type);

// How the value bytes are decoded. AUTO classifies on the payload length, which
// is right for most selectors; U16 forces the first two bytes to be read as a
// little-endian word, for the counters that carry a word plus two zero padding
// bytes (E1..E6 0B: 43 00 00 00 = 67 hours, not a float), and U8 forces a single
// value byte, for the enum selectors whose reply pads a one-byte code out to
// the 10-byte array width.
enum class B509Decode : uint8_t { AUTO, U8, U16 };

// Parse a reply. `answered` stays false if the payload is too short or does not
// echo the register and type of the request.
B509Reply b509_parse_reply(const std::vector<uint8_t> &data, uint8_t reg, uint8_t type,
                           B509Decode decode = B509Decode::AUTO);

}  // namespace vaillant
}  // namespace esphome
