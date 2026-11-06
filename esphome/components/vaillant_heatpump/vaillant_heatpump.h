#pragma once

// Vaillant heat-pump register component.
//
// Two read-only selector families on the same heat pump interface unit:
//   B509 (PB=0xB5 SB=0x09): `54 02 00 <REG> <TYPE>` -> `02 01 <REG> <TYPE> <value>`
//   B51A (PB=0xB5 SB=0x1A): `05 <IDX> <SUBGROUP> <REG>` -> `<IDX> 08 <CLASS> <value>`
//
// References: https://github.com/Project-Helianthus/helianthus-docs-ebus
//   protocols/vaillant/ebus-vaillant-B509-heatpump-register-map.md
//   protocols/vaillant/ebus-vaillant-B51A.md

#include <cstdint>
#include <functional>
#include <utility>
#include <vector>

#include "esphome/core/component.h"
#include "esphome/components/ebus/ebus.h"
#include "esphome/components/binary_sensor/binary_sensor.h"
#include "esphome/components/sensor/sensor.h"
#ifdef USE_TEXT_SENSOR
#include "esphome/components/text_sensor/text_sensor.h"
#endif

#include "vaillant_b509.h"
#include "vaillant_b51a.h"

namespace esphome {
namespace vaillant {

// Outcome of one query, delivered to the entity subscription.
enum class HPState : uint8_t {
  OK,                // value follows
  UNAVAILABLE,       // the device answered, but carries no value (NaN/empty)
  TRANSPORT_FAILED,  // no usable reply (timeout, arbitration, CRC, echo)
};

// One decoded reading. `bytes` keeps the raw value for opaque selectors.
struct HPReading {
  HPState state{HPState::TRANSPORT_FAILED};
  float value{NAN};
  std::vector<uint8_t> bytes;
};

class VaillantHeatPump final : public PollingComponent {
 public:
  void update() override;
  void loop() override;
  void dump_config() override;
  float get_setup_priority() const override { return setup_priority::DATA; }

  void set_ebus_hub(ebus::EBUSHub *hub) { this->hub_ = hub; }
  void set_address(uint8_t address) { this->address_ = address; }

  // B509 subscription. `target` 0 means the component's own address.
  void add_subscription(uint8_t reg, uint8_t type, B509Decode decode, uint8_t target,
                        std::function<void(const HPReading &)> &&callback);

  // B51A subscription. `idx` is the selector's index byte (the register table
  // notes disagree between 0xFF and 0x4D for parts of the group).
  void add_b51a_subscription(uint8_t idx, uint8_t subgroup, uint8_t reg, B51ACodec codec, float scale,
                             uint8_t target, std::function<void(const HPReading &)> &&callback);

 protected:
  struct Query {
    bool b51a{false};
    uint8_t reg{0};
    uint8_t type{0};      // B509 TYPE byte
    uint8_t idx{0};       // B51A IDX byte
    uint8_t subgroup{0};  // B51A subgroup
    uint8_t target{0};
    B509Decode decode{B509Decode::AUTO};
    B51ACodec codec{B51ACodec::F32};
    float scale{1.0f};
    std::function<void(const HPReading &)> callback;
  };

  void poll_one_(size_t index);

  ebus::EBUSHub *hub_{nullptr};
  uint8_t address_{0x08};
  std::vector<Query> queries_;
  // Queries are spread evenly across the update interval instead of being
  // queued in one burst: a burst of 30 requests fills the hub queue and makes
  // it drop polls of the other components. A cycle that does not finish inside
  // one interval is resumed by the next update() rather than restarted.
  size_t next_index_{0};
  uint32_t gap_ms_{2000};
  uint32_t last_sent_ms_{0};
  bool cycle_started_{false};
};

// A sensor backed by one B509 or B51A selector. A reply without a value
// publishes NAN so the entity reads "unknown" instead of a stale value.
class HeatPumpSensor final : public sensor::Sensor, public Component {
 public:
  void setup() override;
  float get_setup_priority() const override { return setup_priority::DATA; }

  void set_parent(VaillantHeatPump *parent) { this->parent_ = parent; }
  void set_target_address(uint8_t address) { this->target_ = address; }
  void set_b509_register(uint8_t reg, uint8_t type, B509Decode decode) {
    this->b51a_ = false;
    this->reg_ = reg;
    this->type_ = type;
    this->decode_ = decode;
  }
  void set_b51a_register(uint8_t idx, uint8_t subgroup, uint8_t reg, B51ACodec codec, float scale) {
    this->b51a_ = true;
    this->idx_ = idx;
    this->subgroup_ = subgroup;
    this->reg_ = reg;
    this->codec_ = codec;
    this->scale_ = scale;
  }

 protected:
  void on_value_(const HPReading &reading);

  VaillantHeatPump *parent_{nullptr};
  bool b51a_{false};
  uint8_t reg_{0};
  uint8_t type_{0};
  uint8_t idx_{0};
  uint8_t subgroup_{0};
  uint8_t target_{0};
  B509Decode decode_{B509Decode::AUTO};
  B51ACodec codec_{B51ACodec::F32};
  float scale_{1.0f};
};

// A binary sensor backed by a 0/1 B509 selector (non-zero means active).
class HeatPumpBinarySensor final : public binary_sensor::BinarySensor, public Component {
 public:
  void setup() override;
  float get_setup_priority() const override { return setup_priority::DATA; }

  void set_parent(VaillantHeatPump *parent) { this->parent_ = parent; }
  void set_target_address(uint8_t address) { this->target_ = address; }
  void set_register(uint8_t reg, uint8_t type) {
    this->reg_ = reg;
    this->type_ = type;
  }

 protected:
  void on_value_(const HPReading &reading);

  VaillantHeatPump *parent_{nullptr};
  uint8_t reg_{0};
  uint8_t type_{0};
  uint8_t target_{0};
};

#ifdef USE_TEXT_SENSOR
// A text sensor backed by one B509 selector. Two shapes share this class:
//   * opaque array registers, published as upper-case hex ("" for the
//     FF-filled "no entries" form);
//   * enum registers with a code -> label table, published as the label, or as
//     the bare code for members we have never observed.
class HeatPumpTextSensor final : public text_sensor::TextSensor, public Component {
 public:
  void setup() override;
  float get_setup_priority() const override { return setup_priority::DATA; }

  void set_parent(VaillantHeatPump *parent) { this->parent_ = parent; }
  void set_target_address(uint8_t address) { this->target_ = address; }
  void set_register(uint8_t reg, uint8_t type, B509Decode decode) {
    this->reg_ = reg;
    this->type_ = type;
    this->decode_ = decode;
  }
  void add_enum_label(uint16_t code, const char *label) { this->enum_labels_.emplace_back(code, label); }
  // Enum mode is a property of the selector, not of the label map: an enum can
  // legitimately have no identified members and must still publish its code
  // instead of falling back to the raw-byte rendering.
  void set_enum(bool is_enum) { this->enum_ = is_enum; }

 protected:
  void on_value_(const HPReading &reading);

  VaillantHeatPump *parent_{nullptr};
  uint8_t reg_{0};
  uint8_t type_{0};
  uint8_t target_{0};
  B509Decode decode_{B509Decode::AUTO};
  bool enum_{false};
  // One entry per known enum member; empty when no member is identified.
  std::vector<std::pair<uint16_t, const char *>> enum_labels_;
};
#endif  // USE_TEXT_SENSOR

}  // namespace vaillant
}  // namespace esphome
