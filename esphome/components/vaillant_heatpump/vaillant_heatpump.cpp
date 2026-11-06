#include "vaillant_heatpump.h"

#include <algorithm>
#include <cmath>
#include <cstdio>

namespace esphome {
namespace vaillant {

static const char *const TAG = "vaillant_heatpump";
static const uint8_t B509_PB = 0xB5;
static const uint8_t B509_SB = 0x09;
static const uint8_t B51A_SB = 0x1A;

void VaillantHeatPump::update() {
  // Resume an unfinished cycle instead of restarting it. A cycle that overruns
  // the interval (a longer subscription list, or a hub that is being starved by
  // the other components) would otherwise be reset to index 0 every interval,
  // and the tail of the list would never be polled at all.
  if (this->cycle_started_ && this->next_index_ < this->queries_.size()) {
    ESP_LOGD(TAG, "Poll cycle still at %u/%u queries, continuing", static_cast<unsigned>(this->next_index_),
             static_cast<unsigned>(this->queries_.size()));
    return;
  }
  // Start a new cycle; loop() paces the individual queries across the interval.
  const uint32_t interval = this->get_update_interval();
  const uint32_t count = static_cast<uint32_t>(this->queries_.empty() ? 1 : this->queries_.size());
  this->gap_ms_ = std::max<uint32_t>(200, interval / count);
  this->next_index_ = 0;
  this->cycle_started_ = true;
}

void VaillantHeatPump::loop() {
  if (!this->cycle_started_ || this->next_index_ >= this->queries_.size()) {
    return;
  }
  const uint32_t now = millis();
  if (this->last_sent_ms_ != 0 && now - this->last_sent_ms_ < this->gap_ms_) {
    return;
  }
  this->poll_one_(this->next_index_++);
  this->last_sent_ms_ = now;
}

void VaillantHeatPump::add_subscription(uint8_t reg, uint8_t type, B509Decode decode, uint8_t target,
                                        std::function<void(const HPReading &)> &&callback) {
  Query query;
  query.reg = reg;
  query.type = type;
  query.decode = decode;
  query.target = target;
  query.callback = std::move(callback);
  this->queries_.push_back(std::move(query));
}

void VaillantHeatPump::add_b51a_subscription(uint8_t idx, uint8_t subgroup, uint8_t reg, B51ACodec codec,
                                             float scale, uint8_t target,
                                             std::function<void(const HPReading &)> &&callback) {
  Query query;
  query.b51a = true;
  query.reg = reg;
  query.idx = idx;
  query.subgroup = subgroup;
  query.codec = codec;
  query.scale = scale;
  query.target = target;
  query.callback = std::move(callback);
  this->queries_.push_back(std::move(query));
}

void VaillantHeatPump::poll_one_(size_t index) {
  const Query &query = this->queries_[index];
  const uint8_t target = query.target != 0 ? query.target : this->address_;
  const std::vector<uint8_t> payload =
      query.b51a ? b51a_build_request(query.idx, query.subgroup, query.reg)
                 : b509_build_request(query.reg, query.type);
  const uint8_t sb = query.b51a ? B51A_SB : B509_SB;

  bool queued = this->hub_->send_request(
      target, B509_PB, sb, payload,
      [this, index](bool success, const ebus::EBUSResponse &response) {
        const Query &q = this->queries_[index];
        HPReading reading;
        if (!success) {
          reading.state = HPState::TRANSPORT_FAILED;
          q.callback(reading);
          return;
        }
        if (q.b51a) {
          B51AReply reply = b51a_parse_reply(response.data, q.idx);
          if (!reply.answered) {
            ESP_LOGW(TAG, "B51A reply for IDX %02X subgroup %02X register %02X is unusable (%u bytes)",
                     q.idx, q.subgroup, q.reg, static_cast<unsigned>(response.data.size()));
            reading.state = HPState::TRANSPORT_FAILED;
            q.callback(reading);
            return;
          }
          reading.bytes = reply.bytes;
          if (!reply.has_value) {
            reading.state = HPState::UNAVAILABLE;
            q.callback(reading);
            return;
          }
          reading.value = b51a_decode_value(reply.bytes, q.codec, q.scale);
          reading.state = std::isnan(reading.value) ? HPState::UNAVAILABLE : HPState::OK;
          q.callback(reading);
          return;
        }
        B509Reply reply = b509_parse_reply(response.data, q.reg, q.type, q.decode);
        if (!reply.answered) {
          ESP_LOGW(TAG, "B509 reply for register %02X %02X has %u bytes or a foreign echo", q.reg, q.type,
                   static_cast<unsigned>(response.data.size()));
          reading.state = HPState::TRANSPORT_FAILED;
          q.callback(reading);
          return;
        }
        reading.bytes = reply.bytes;
        if (reply.kind == B509ValueKind::NONE || (reply.kind == B509ValueKind::F32 && std::isnan(reply.value))) {
          reading.state = HPState::UNAVAILABLE;
          q.callback(reading);
          return;
        }
        reading.value = reply.value;
        reading.state = HPState::OK;
        q.callback(reading);
      });
  if (!queued) {
    ESP_LOGW(TAG, "eBUS hub queue full, dropping query (reg=%02X type=%02X idx=%02X)", query.reg, query.type,
             query.idx);
  }
}

void VaillantHeatPump::dump_config() {
  ESP_LOGCONFIG(TAG, "Vaillant Heat Pump registers:");
  ESP_LOGCONFIG(TAG, "  Address: 0x%02X", this->address_);
  ESP_LOGCONFIG(TAG, "  Subscriptions: %u", static_cast<unsigned>(this->queries_.size()));
}

// ---- sensor entity -----------------------------------------------------------

void HeatPumpSensor::setup() {
  if (this->b51a_) {
    this->parent_->add_b51a_subscription(
        this->idx_, this->subgroup_, this->reg_, this->codec_, this->scale_, this->target_,
        [this](const HPReading &reading) { this->on_value_(reading); });
  } else {
    this->parent_->add_subscription(this->reg_, this->type_, this->decode_, this->target_,
                                    [this](const HPReading &reading) { this->on_value_(reading); });
  }
}

void HeatPumpSensor::on_value_(const HPReading &reading) {
  switch (reading.state) {
    case HPState::OK:
      this->publish_state(reading.value);
      break;
    case HPState::UNAVAILABLE:
      // The device has no value for this selector: unknown, not zero.
      this->publish_state(NAN);
      break;
    case HPState::TRANSPORT_FAILED:
      // Keep the last state; the next poll cycle retries.
      break;
  }
}

// ---- binary sensor entity ----------------------------------------------------

void HeatPumpBinarySensor::setup() {
  this->parent_->add_subscription(this->reg_, this->type_, B509Decode::AUTO, this->target_,
                                  [this](const HPReading &reading) { this->on_value_(reading); });
}

void HeatPumpBinarySensor::on_value_(const HPReading &reading) {
  switch (reading.state) {
    case HPState::OK:
      this->publish_state(reading.value > 0.5f);
      break;
    case HPState::UNAVAILABLE:
      this->publish_state(false);
      break;
    case HPState::TRANSPORT_FAILED:
      // Keep the last state; the next poll cycle retries.
      break;
  }
}

#ifdef USE_TEXT_SENSOR
// ---- text sensor entity ------------------------------------------------------

void HeatPumpTextSensor::setup() {
  this->parent_->add_subscription(this->reg_, this->type_, this->decode_, this->target_,
                                  [this](const HPReading &reading) { this->on_value_(reading); });
}

void HeatPumpTextSensor::on_value_(const HPReading &reading) {
  // Enum registers: publish the member name, or the bare code for a member we
  // have never observed (every enum set here is still open, so a new code must
  // stay visible rather than collapse into a guess).
  if (this->enum_) {
    switch (reading.state) {
      case HPState::OK: {
        const uint16_t code = static_cast<uint16_t>(lroundf(reading.value));
        for (const auto &entry : this->enum_labels_) {
          if (entry.first == code) {
            this->publish_state(entry.second);
            return;
          }
        }
        char buffer[8];
        snprintf(buffer, sizeof(buffer), "%u", static_cast<unsigned>(code));
        this->publish_state(buffer);
        return;
      }
      case HPState::UNAVAILABLE:
        this->publish_state("");
        return;
      case HPState::TRANSPORT_FAILED:
        // Keep the last state; the next poll cycle retries.
        return;
    }
  }

  switch (reading.state) {
    case HPState::OK: {
      // The observed array registers answer with a FF-filled body when they
      // carry no entries; publish an empty string for that form.
      bool all_ff = !reading.bytes.empty();
      for (uint8_t b : reading.bytes) {
        if (b != 0xFF) {
          all_ff = false;
          break;
        }
      }
      if (all_ff) {
        this->publish_state("");
        break;
      }
      char buffer[3 * 12 + 1];
      size_t pos = 0;
      for (size_t i = 0; i < reading.bytes.size() && pos + 3 < sizeof(buffer); i++) {
        pos += snprintf(buffer + pos, sizeof(buffer) - pos, i == 0 ? "%02X" : " %02X", reading.bytes[i]);
      }
      this->publish_state(buffer);
      break;
    }
    case HPState::UNAVAILABLE:
      this->publish_state("");
      break;
    case HPState::TRANSPORT_FAILED:
      break;
  }
}
#endif  // USE_TEXT_SENSOR

}  // namespace vaillant
}  // namespace esphome
