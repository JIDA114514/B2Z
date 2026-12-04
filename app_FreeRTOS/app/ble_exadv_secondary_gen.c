#include <math.h>
#include <stdint.h>
#include <string.h>

#include "app_config.h"
#include "ble_exadv_secondary_gen.h"

#ifdef XILINX_PLATFORM
#include "xtime_l.h"
#endif

#define BLE_EXADV_DEFAULT_CHANNEL          39u
#define BLE_EXADV_PREAMBLE_AND_AA_LEN      5u
#define BLE_EXADV_CRC_LEN                  3u
#define BLE_EXADV_MAX_PDU_BYTES            257u
#define BLE_EXADV_MAX_LL_PAYLOAD_BYTES \
	(BLE_EXADV_PREAMBLE_AND_AA_LEN + BLE_EXADV_MAX_PDU_BYTES + \
	 BLE_EXADV_CRC_LEN)
#define BLE_EXADV_MAX_IQ_WORDS             132000u
#define BLE_EXADV_PRIMARY_IQ_WORDS         10000u
#define BLE_EXADV_SPS_HIGH                 768u
#define BLE_EXADV_DECIM                    25u
#define BLE_EXADV_SPAN                     4u
#define BLE_EXADV_TAPS                     (BLE_EXADV_SPAN * BLE_EXADV_SPS_HIGH)
#define BLE_EXADV_BT                       0.5f
#define BLE_EXADV_IQ_AMPLITUDE             10000
#define BLE_EXADV_OUTPUT_SAMPLE_RATE       30720000u
#define BLE_EXADV_POST_PAD_US              10u
#define BLE_EXADV_POST_PAD_WORDS \
	((uint32_t)((((uint64_t)BLE_EXADV_OUTPUT_SAMPLE_RATE * \
		      BLE_EXADV_POST_PAD_US) + 500000ULL) / 1000000ULL) * 2u)

#define BLE_EXT_ADV_MODE_CONNECTABLE       0x01u
#define BLE_EXT_ADV_MODE_NONCONN_NONSCAN   0x00u
#define BLE_EXT_HDR_FLAG_ADVA              0x01u
#define BLE_EXT_HDR_FLAG_ADI               0x08u
#define BLE_EXT_HDR_FLAG_AUX_PTR           0x10u
#define BLE_AD_TYPE_FLAGS                  0x01u
#define BLE_AD_TYPE_COMPLETE_LOCAL_NAME    0x09u
#define BLE_AD_TYPE_MANUFACTURER           0xFFu
#define BLE_PDU_TYPE_ADV_EXT_IND           0x07u

#define ZIGBEE_PREAMBLE_BYTES              4u
#define ZIGBEE_SFD                         0xA7u
#define ZIGBEE_MAX_FRAME_BYTES \
	(ZIGBEE_PREAMBLE_BYTES + 1u + 1u + \
	 BLE_EXADV_SECONDARY_GEN_MAX_PAYLOAD_BYTES + 2u)
#define BLUEBEE_MAX_BYTES                  ((ZIGBEE_MAX_FRAME_BYTES * 32u) / 8u)
#define BLE_EXADV_ADV_DATA_MAX_BYTES       255u

#ifndef M_PI
#define M_PI 3.14159265358979323846
#endif

static const uint8_t g_ble_preamble_and_aa[BLE_EXADV_PREAMBLE_AND_AA_LEN] = {
	0xAAu, 0xD6u, 0xBEu, 0x89u, 0x8Eu,
};

static const uint8_t g_default_mac[6] = {
	0xC1u, 0xA2u, 0xA3u, 0xA4u, 0xA5u, 0xA6u,
};

static const char g_default_name[] = "S";

static const uint8_t
g_default_zigbee_payload[BLE_EXADV_SECONDARY_GEN_MAX_PAYLOAD_BYTES] = {
	0x00u, 0x01u, 0x02u, 0x03u, 0x04u, 0x05u, 0x06u, 0x07u,
	0x08u, 0x09u, 0x0Au, 0x0Bu, 0x0Cu, 0x0Du, 0x0Eu, 0x0Fu,
	0x10u, 0x11u, 0x12u, 0x13u, 0x14u, 0x15u, 0x16u, 0x17u,
	0x18u, 0x19u, 0x1Au, 0x1Bu, 0x1Cu, 0x1Du, 0x1Eu, 0x1Fu,
	0x20u, 0x21u, 0x22u, 0x23u, 0x24u, 0x25u, 0x26u, 0x27u,
	0x28u, 0x29u, 0x2Au, 0x2Bu, 0x2Cu, 0x2Du,
};

static const uint16_t g_bluebee_gfsk_symbol_map[16] = {
	0x419Fu, 0x0E77u, 0x999Eu, 0x667Au,
	0x9DC3u, 0x770Eu, 0xDC39u, 0x70E7u,
	0xBCF5u, 0xB3D7u, 0xCD5Fu, 0x357Fu,
	0xD5FCu, 0x57F3u, 0x5BCFu, 0x6F3Du,
};

static uint8_t g_zigbee_payload[BLE_EXADV_SECONDARY_GEN_MAX_PAYLOAD_BYTES];
static uint8_t g_zigbee_frame[ZIGBEE_MAX_FRAME_BYTES];
static uint8_t g_bluebee_bytes[BLUEBEE_MAX_BYTES];
static uint8_t g_adv_data[BLE_EXADV_ADV_DATA_MAX_BYTES];
static uint8_t g_pdu[BLE_EXADV_MAX_PDU_BYTES];
static uint8_t g_crc[BLE_EXADV_CRC_LEN];
static uint8_t g_ll_payload[BLE_EXADV_MAX_LL_PAYLOAD_BYTES];
static uint32_t g_ieee_iq_words[BLE_EXADV_MAX_IQ_WORDS]
	__attribute__((aligned(64)));
static uint32_t g_iq_words[BLE_EXADV_MAX_IQ_WORDS]
	__attribute__((aligned(64)));
static uint32_t g_control_primary_iq_words[BLE_EXADV_PRIMARY_IQ_WORDS]
	__attribute__((aligned(64)));
static uint8_t g_control_primary_pdu[9];
static uint8_t g_ble_control_record[B2Z_CAPACITY_RECORD_BASE + B2Z_CAPACITY_MAX_BLE_EXTRA];
static float g_gfsk_taps[BLE_EXADV_TAPS];
static float g_gfsk_tap_prefix[BLE_EXADV_TAPS + 1u];
static uint8_t g_gfsk_taps_ready;
static struct ble_exadv_secondary_gen_meta g_meta;

static uint32_t pack_iq_word(int16_t i, int16_t q)
{
	return (uint32_t)(uint16_t)i | ((uint32_t)(uint16_t)q << 16);
}

static int32_t round_float_to_int(float x)
{
	return (int32_t)(x >= 0.0f ? (x + 0.5f) : (x - 0.5f));
}

static float wrap_pi(float x)
{
	const float two_pi = 2.0f * (float)M_PI;

	while (x > (float)M_PI)
		x -= two_pi;
	while (x < -(float)M_PI)
		x += two_pi;

	return x;
}

static uint64_t timing_now(void)
{
#ifdef XILINX_PLATFORM
	XTime now;

	XTime_GetTime(&now);
	return (uint64_t)now;
#else
	return 0u;
#endif
}

static uint32_t timing_elapsed_us(uint64_t start, uint64_t end)
{
#ifdef XILINX_PLATFORM
	uint64_t us;

	if (end <= start)
		return 0u;
	us = ((end - start) * 1000000ULL) / COUNTS_PER_SECOND;
	return us > 0xFFFFFFFFULL ? 0xFFFFFFFFu : (uint32_t)us;
#else
	(void)start;
	(void)end;
	return 0u;
#endif
}

static void init_gfsk_taps(void)
{
	const float alpha = sqrtf(logf(2.0f) / 2.0f) / BLE_EXADV_BT;
	const float inv_sps = 1.0f / (float)BLE_EXADV_SPS_HIGH;
	const float half = (float)BLE_EXADV_TAPS / 2.0f;
	float sum = 0.0f;

	if (g_gfsk_taps_ready)
		return;

	for (uint32_t n = 0u; n < BLE_EXADV_TAPS; n++) {
		float t = ((float)n - half) * inv_sps;
		float x = (float)M_PI * t / alpha;
		float h = (sqrtf((float)M_PI) / alpha) * expf(-(x * x));

		g_gfsk_taps[n] = h;
		sum += h;
	}

	if (sum != 0.0f) {
		float inv_sum = 1.0f / sum;

		for (uint32_t n = 0u; n < BLE_EXADV_TAPS; n++)
			g_gfsk_taps[n] *= inv_sum;
	}

	g_gfsk_tap_prefix[0] = 0.0f;
	for (uint32_t n = 0u; n < BLE_EXADV_TAPS; n++)
		g_gfsk_tap_prefix[n + 1u] =
			g_gfsk_tap_prefix[n] + g_gfsk_taps[n];

	g_gfsk_taps_ready = 1u;
}

static uint16_t crc16_ccitt_reflected(const uint8_t *data, uint32_t len)
{
	uint16_t crc = 0x0000u;

	for (uint32_t i = 0u; i < len; i++) {
		crc ^= data[i];
		for (uint32_t bit = 0u; bit < 8u; bit++) {
			if (crc & 1u)
				crc = (uint16_t)((crc >> 1) ^ 0x8408u);
			else
				crc >>= 1;
		}
	}

	return crc;
}

static uint16_t b2z_control_crc16(const uint8_t *data, uint32_t len)
{
	uint16_t crc = 0xFFFFu;

	for (uint32_t i = 0u; i < len; i++) {
		crc ^= (uint16_t)data[i] << 8;
		for (uint32_t bit = 0u; bit < 8u; bit++) {
			if (crc & 0x8000u)
				crc = (uint16_t)(((uint32_t)crc << 1) ^ 0x1021u);
			else
				crc = (uint16_t)((uint32_t)crc << 1);
		}
	}
	return crc;
}

static void put_le16(uint8_t *dst, uint16_t value)
{
	dst[0] = (uint8_t)value;
	dst[1] = (uint8_t)(value >> 8);
}

static void put_le32(uint8_t *dst, uint32_t value)
{
	for (uint32_t i = 0u; i < 4u; i++)
		dst[i] = (uint8_t)(value >> (8u * i));
}

static int32_t build_control_record(uint8_t out[B2Z_CONTROL_RECORD_BYTES],
				    const struct b2z_control_packet *packet,
				    uint16_t target, uint8_t opcode,
				    uint16_t arg)
{
	uint16_t crc;

	if (!out || !packet || packet->run_id == 0u ||
	    packet->period_ms == 0u ||
	    (uint64_t)packet->slot_index * packet->period_ms !=
		packet->ref_tick_ms)
		return -1;
	if (packet->command_id == 0u) {
		if (target != 0u || opcode != 0u || arg != 0u ||
		    packet->execute_at_ms != 0u || packet->valid_until_ms != 0u)
			return -1;
	} else if (target == 0u || opcode > 2u ||
		   packet->ref_tick_ms > packet->valid_until_ms ||
		   packet->valid_until_ms >= packet->execute_at_ms) {
		return -1;
	}

	out[0] = 0xB2u;
	out[1] = 0x43u;
	out[2] = 1u;
	out[3] = packet->command_id ? 1u : 0u;
	put_le16(&out[4], packet->run_id);
	put_le32(&out[6], packet->slot_index);
	put_le32(&out[10], packet->ref_tick_ms);
	put_le16(&out[14], packet->period_ms);
	put_le32(&out[16], packet->command_id);
	put_le16(&out[20], target);
	out[22] = opcode;
	put_le16(&out[23], arg);
	put_le32(&out[25], packet->execute_at_ms);
	put_le32(&out[29], packet->valid_until_ms);
	crc = b2z_control_crc16(out, 33u);
	put_le16(&out[33], crc);
	return 0;
}

int32_t b2z_capacity_budget(uint32_t ble_extra, uint32_t ieee_extra)
{
	/* Bounds first avoid overflow on untrusted serial integers. */
	if (ble_extra > 26u || ieee_extra > 6u || ble_extra + 4u * ieee_extra > 26u)
		return -1;
	return (int32_t)(229u + ble_extra + 4u * ieee_extra);
}

static void extend_capacity_record(uint8_t *out, const struct b2z_control_packet *p,
                                  uint32_t length, uint32_t side)
{
	uint32_t state = 0xB2430200u ^ ((uint32_t)p->run_id << 16) ^
		p->slot_index ^ (side * 0x9E3779B9u);
	out[2] = 2u;
	out[33] = (uint8_t)length;
	for (uint32_t i = 0; i < length; i++) {
		state = state * 1664525u + 1013904223u;
		out[34u + i] = (uint8_t)(state >> 24);
	}
	put_le16(&out[34u + length], b2z_control_crc16(out, 34u + length));
}

/* C1 is self-contained: ref=slot*period; deltas are unsigned milliseconds. */
static int32_t compact_record(uint8_t *out, const struct b2z_control_packet *p,
                              uint32_t n, uint32_t side)
{
 uint8_t v2[62];
 if (!p || n > (side == 1u ? 26u : 6u) || !p->command_id ||
     p->execute_at_ms < p->ref_tick_ms ||
     p->execute_at_ms - p->ref_tick_ms > 65535u ||
     build_control_record(v2, p, side == 1u ? p->ble_target : p->zigbee_target,
         side == 1u ? p->ble_opcode : p->zigbee_opcode,
         side == 1u ? p->ble_arg : p->zigbee_arg) < 0)
  return -1;
 extend_capacity_record(v2, p, n, side);
 out[0]=0xC1; out[1]=1;
 put_le16(out+2,p->run_id); put_le32(out+4,p->slot_index);
 put_le16(out+8,p->period_ms); put_le32(out+10,p->command_id);
 memcpy(out+14,v2+20,5);
 put_le16(out+19,p->valid_until_ms-p->ref_tick_ms);
 put_le16(out+21,p->execute_at_ms-p->ref_tick_ms);
 out[23]=n; memcpy(out+24,v2+34,n);
 put_le16(out+24+n,b2z_control_crc16(out,24+n));
 return 0;
}

/* UC1 keeps application bytes stable across attempts. Zero-command records
 * carry zero padding of the configured length, preserving the joint layout. */
static int32_t uc1_record(uint8_t *out, const struct b2z_control_packet *p,
                          uint32_t n, uint32_t side)
{
 uint8_t core[35];
 if (!p || (side != 1u && side != 2u) || n > (side == 1u ? 26u : 6u) ||
     build_control_record(core,p,side==1u?p->ble_target:p->zigbee_target,
         side==1u?p->ble_opcode:p->zigbee_opcode,
         side==1u?p->ble_arg:p->zigbee_arg)<0 ||
     (core[22]==0u && (core[23] || core[24])) ||
     (p->command_id && p->execute_at_ms-p->ref_tick_ms>65535u)) return -1;
 memset(out,0,26u+n);
 out[0]=0xC1; out[1]=p->command_id ? 0x11 : 0x10;
 put_le16(out+2,p->run_id);put_le32(out+4,p->slot_index);
 put_le16(out+8,p->period_ms);put_le32(out+10,p->command_id);
 memcpy(out+14,core+20,5);out[23]=(uint8_t)n;
 if (p->command_id) {
  put_le16(out+19,p->valid_until_ms-p->ref_tick_ms);
  put_le16(out+21,p->execute_at_ms-p->ref_tick_ms);
  uint32_t state=0xB2430100u ^ ((uint32_t)p->run_id<<16) ^
      p->command_id ^ (side*0x9E3779B9u);
  for(uint32_t i=0;i<n;i++) {state=state*1664525u+1013904223u;out[24+i]=state>>24;}
 }
 put_le16(out+24+n,b2z_control_crc16(out,24+n));
 return 0;
}

int32_t b2z_uc1_cost(uint32_t b, uint32_t z, uint8_t mode)
{
 if(b2z_capacity_budget(b,z)<0 || mode<1u || mode>3u) return -1;
 if(mode!=3u) return (int32_t)(1648u+8u*b+32u*z);
 uint32_t length=26u+b;
 return (int32_t)(8u*((length<=27u ? 20u+length :
          35u*((length+11u)/12u)+length)+136u+4u*z));
}

static int32_t build_zigbee_frame(const uint8_t *payload,
				  uint32_t payload_len,
				  uint32_t *frame_len)
{
	uint16_t fcs;
	uint32_t off = 0u;

	if (!payload || payload_len == 0u ||
	    payload_len > BLE_EXADV_SECONDARY_GEN_MAX_PAYLOAD_BYTES)
		return -1;

	memcpy(g_zigbee_payload, payload, payload_len);
	memset(g_zigbee_frame, 0, ZIGBEE_PREAMBLE_BYTES);
	off += ZIGBEE_PREAMBLE_BYTES;
	g_zigbee_frame[off++] = ZIGBEE_SFD;
	g_zigbee_frame[off++] = (uint8_t)(payload_len + 2u);
	memcpy(&g_zigbee_frame[off], g_zigbee_payload, payload_len);
	off += payload_len;

	fcs = crc16_ccitt_reflected(g_zigbee_payload, payload_len);
	g_zigbee_frame[off++] = (uint8_t)(fcs & 0xFFu);
	g_zigbee_frame[off++] = (uint8_t)(fcs >> 8);

	*frame_len = off;

	return 0;
}

static uint8_t get_frame_bit_lsb_first(uint32_t bit_idx)
{
	return (uint8_t)((g_zigbee_frame[bit_idx >> 3] >>
			  (bit_idx & 7u)) & 1u);
}

static uint8_t get_python_symbol(uint32_t bit_idx)
{
	uint8_t symbol = 0u;

	for (uint32_t i = 0u; i < 4u; i++) {
		symbol <<= 1;
		symbol |= get_frame_bit_lsb_first(bit_idx + i);
	}

	return symbol;
}

static uint32_t build_bluebee_bytes(uint32_t frame_len)
{
	uint32_t out_bit = 0u;
	uint32_t bluebee_byte_count;

	memset(g_bluebee_bytes, 0, sizeof(g_bluebee_bytes));

	for (uint32_t bit = 0u; bit < (frame_len * 8u); bit += 4u) {
		uint8_t symbol = get_python_symbol(bit);
		uint16_t mapped = g_bluebee_gfsk_symbol_map[symbol];

		for (uint32_t k = 0u; k < 16u; k++) {
			if ((mapped >> k) & 1u)
				g_bluebee_bytes[out_bit >> 3] |=
					(uint8_t)(1u << (out_bit & 7u));
			out_bit++;
		}
	}

	bluebee_byte_count = (out_bit + 7u) / 8u;

	return bluebee_byte_count;
}

static uint32_t append_complete_local_name(uint8_t *out, uint32_t off)
{
	uint32_t name_len = sizeof(g_default_name) - 1u;

	out[off++] = (uint8_t)(name_len + 1u);
	out[off++] = BLE_AD_TYPE_COMPLETE_LOCAL_NAME;
	memcpy(&out[off], g_default_name, name_len);
	off += name_len;

	return off;
}

static int32_t build_adv_data(uint32_t bluebee_byte_count,
			      uint32_t *bluebee_start,
			      uint32_t *adv_data_len)
{
	uint32_t off = 0u;
	uint32_t ad_len = bluebee_byte_count + 3u;

	g_adv_data[off++] = 0x02u;
	g_adv_data[off++] = BLE_AD_TYPE_FLAGS;
	g_adv_data[off++] = 0x06u;
	off = append_complete_local_name(g_adv_data, off);

	*bluebee_start = off + 4u;
	if ((off + 4u + bluebee_byte_count) > sizeof(g_adv_data) ||
	    ad_len > 0xFFu)
		return -1;

	g_adv_data[off++] = (uint8_t)ad_len;
	g_adv_data[off++] = BLE_AD_TYPE_MANUFACTURER;
	g_adv_data[off++] = 0xFFu;
	g_adv_data[off++] = 0xFFu;
	memcpy(&g_adv_data[off], g_bluebee_bytes, bluebee_byte_count);
	off += bluebee_byte_count;

	*adv_data_len = off;

	return 0;
}

static int32_t build_control_adv_data(uint32_t bluebee_byte_count, uint32_t ble_len,
				      uint32_t *bluebee_start,
				      uint32_t *adv_data_len)
{
	uint32_t off = 0u;
	uint32_t ad_len = 1u + 2u + ble_len +
			  bluebee_byte_count;

	if (!bluebee_start || !adv_data_len || ad_len > 0xFFu ||
	    3u + 1u + ad_len > sizeof(g_adv_data))
		return -1;
	g_adv_data[off++] = 0x02u;
	g_adv_data[off++] = BLE_AD_TYPE_FLAGS;
	g_adv_data[off++] = 0x06u;
	g_adv_data[off++] = (uint8_t)ad_len;
	g_adv_data[off++] = BLE_AD_TYPE_MANUFACTURER;
	g_adv_data[off++] = 0xFFu;
	g_adv_data[off++] = 0xFFu;
	memcpy(&g_adv_data[off], g_ble_control_record,
	       ble_len);
	off += ble_len;
	*bluebee_start = off;
	memcpy(&g_adv_data[off], g_bluebee_bytes, bluebee_byte_count);
	off += bluebee_byte_count;
	*adv_data_len = off;
	return 0;
}

static uint8_t bt_swap_bits(uint8_t v)
{
	uint8_t r = 0u;

	for (uint8_t i = 0u; i < 8u; i++) {
		r <<= 1;
		r |= (uint8_t)(v & 1u);
		v >>= 1;
	}

	return r;
}

static void bt_crc24_adv(const uint8_t *data, uint32_t length, uint8_t out[3])
{
	out[0] = 0x55u;
	out[1] = 0x55u;
	out[2] = 0x55u;

	for (uint32_t i = 0u; i < length; i++) {
		uint8_t d = data[i];

		for (uint8_t b = 0u; b < 8u; b++) {
			uint8_t t = (uint8_t)((out[0] >> 7) & 1u);

			out[0] <<= 1;
			if (out[1] & 0x80u)
				out[0] |= 1u;

			out[1] <<= 1;
			if (out[2] & 0x80u)
				out[1] |= 1u;

			out[2] <<= 1;

			if ((d & 1u) != t) {
				out[2] ^= 0x5Bu;
				out[1] ^= 0x06u;
			}

			d >>= 1;
		}
	}

	out[0] = bt_swap_bits(out[0]);
	out[1] = bt_swap_bits(out[1]);
	out[2] = bt_swap_bits(out[2]);
}

static void bt_whiten(const uint8_t *in, uint32_t len,
		      uint8_t channel, uint8_t *out)
{
	uint8_t lfsr = (uint8_t)(bt_swap_bits(channel) | 0x02u);

	for (uint32_t n = 0u; n < len; n++) {
		uint8_t d = bt_swap_bits(in[n]);

		for (uint8_t mask = 0x80u; mask != 0u; mask >>= 1) {
			if (lfsr & 0x80u) {
				lfsr ^= 0x11u;
				d ^= mask;
			}
			lfsr <<= 1;
		}

		out[n] = bt_swap_bits(d);
	}
}

static int32_t build_secondary_ll_payload(uint32_t adv_data_len,
					  uint32_t bluebee_start,
					  uint32_t bluebee_byte_count,
					  uint16_t did, uint8_t adv_mode,
					  uint8_t whitening_channel,
					  uint32_t *pdu_len,
					  uint32_t *ll_payload_len)
{
	uint8_t ext_header[9];
	uint8_t whiten_in[BLE_EXADV_MAX_PDU_BYTES + BLE_EXADV_CRC_LEN];
	uint8_t whitening_mask[BLE_EXADV_MAX_PDU_BYTES + BLE_EXADV_CRC_LEN];
	uint32_t off = 0u;
	uint32_t ext_payload_len;
	uint32_t bluebee_pdu_start;

	ext_header[0] = BLE_EXT_HDR_FLAG_ADVA | BLE_EXT_HDR_FLAG_ADI;
	for (uint32_t i = 0u; i < sizeof(g_default_mac); i++)
		ext_header[1u + i] =
			g_default_mac[sizeof(g_default_mac) - 1u - i];
	ext_header[7] = (uint8_t)did;
	ext_header[8] = (uint8_t)(did >> 8);

	ext_payload_len = 1u + sizeof(ext_header) + adv_data_len;
	if (ext_payload_len > 255u)
		return -1;

	g_pdu[off++] = 0x40u | BLE_PDU_TYPE_ADV_EXT_IND;
	g_pdu[off++] = (uint8_t)ext_payload_len;
	g_pdu[off++] = (uint8_t)(sizeof(ext_header) | (adv_mode << 6));
	memcpy(&g_pdu[off], ext_header, sizeof(ext_header));
	off += sizeof(ext_header);
	memcpy(&g_pdu[off], g_adv_data, adv_data_len);
	off += adv_data_len;

	bluebee_pdu_start = 2u + 1u + sizeof(ext_header) + bluebee_start;
	memset(whiten_in, 0, off + BLE_EXADV_CRC_LEN);
	bt_whiten(whiten_in, off + BLE_EXADV_CRC_LEN,
		  whitening_channel, whitening_mask);
	for (uint32_t i = 0u; i < bluebee_byte_count; i++)
		g_pdu[bluebee_pdu_start + i] ^=
			whitening_mask[bluebee_pdu_start + i];

	bt_crc24_adv(g_pdu, off, g_crc);
	memcpy(whiten_in, g_pdu, off);
	memcpy(&whiten_in[off], g_crc, sizeof(g_crc));
	memcpy(g_ll_payload, g_ble_preamble_and_aa,
	       sizeof(g_ble_preamble_and_aa));
	bt_whiten(whiten_in, off + sizeof(g_crc), whitening_channel,
		  &g_ll_payload[sizeof(g_ble_preamble_and_aa)]);

	*pdu_len = off;
	*ll_payload_len = sizeof(g_ble_preamble_and_aa) + off + sizeof(g_crc);

	return 0;
}

static uint8_t get_ll_bit_lsb_first(const uint8_t *bytes, uint32_t bit_idx)
{
	return (uint8_t)((bytes[bit_idx >> 3] >> (bit_idx & 7u)) & 1u);
}

static int32_t build_iq_from_ll_payload(const uint8_t *ll_payload,
					uint32_t ll_payload_len,
					uint32_t *out_iq,
					uint32_t out_capacity,
					uint32_t *iq_word_count)
{
	uint32_t bit_count = ll_payload_len * 8u;
	uint32_t high_count = bit_count * BLE_EXADV_SPS_HIGH;
	uint32_t out_samples = ((high_count - 1u) / BLE_EXADV_DECIM) + 1u;
	uint32_t out_words = (out_samples * 2u) + BLE_EXADV_POST_PAD_WORDS;
	float phase_step =
		(float)M_PI / (2.0f * (float)BLE_EXADV_SPS_HIGH);
	float phase_step_decim = phase_step * (float)BLE_EXADV_DECIM;
	float phase = 0.0f;
	uint32_t w = 0u;

	if (!ll_payload || !out_iq || !iq_word_count ||
	    out_words > out_capacity)
		return -1;

	init_gfsk_taps();

	for (uint32_t n_out = 0u; n_out < out_samples; n_out++) {
		uint32_t n = n_out * BLE_EXADV_DECIM;
		int32_t start = (int32_t)n - (int32_t)(BLE_EXADV_TAPS / 2u);
		float acc = 0.0f;
		int32_t ii;
		int32_t qq;

		{
			int32_t valid_start = start > 0 ? start : 0;
			int32_t valid_end = start + (int32_t)BLE_EXADV_TAPS;

			if (valid_end > (int32_t)high_count)
				valid_end = (int32_t)high_count;
			if (valid_start < valid_end) {
				uint32_t first_bit =
					(uint32_t)valid_start / BLE_EXADV_SPS_HIGH;
				uint32_t last_bit =
					(uint32_t)(valid_end - 1) / BLE_EXADV_SPS_HIGH;

				for (uint32_t bit_idx = first_bit;
				     bit_idx <= last_bit; bit_idx++) {
					int32_t symbol_start =
						(int32_t)(bit_idx * BLE_EXADV_SPS_HIGH);
					int32_t symbol_end = symbol_start +
						(int32_t)BLE_EXADV_SPS_HIGH;
					int32_t interval_start =
						valid_start > symbol_start ? valid_start : symbol_start;
					int32_t interval_end =
						valid_end < symbol_end ? valid_end : symbol_end;
					uint32_t tap_start = (uint32_t)(interval_start - start);
					uint32_t tap_end = (uint32_t)(interval_end - start);
					float tap_sum = g_gfsk_tap_prefix[tap_end] -
						g_gfsk_tap_prefix[tap_start];
					float sym = get_ll_bit_lsb_first(ll_payload,
									  bit_idx) ?
						1.0f : -1.0f;

					acc += tap_sum * sym;
				}
			}
		}

		phase += acc * phase_step_decim;
		phase = wrap_pi(phase);
		ii = round_float_to_int(cosf(phase) *
					(float)BLE_EXADV_IQ_AMPLITUDE);
		qq = round_float_to_int(sinf(phase) *
					(float)BLE_EXADV_IQ_AMPLITUDE);

		if (ii > 32767)
			ii = 32767;
		if (ii < -32768)
			ii = -32768;
		if (qq > 32767)
			qq = 32767;
		if (qq < -32768)
			qq = -32768;

		out_iq[w++] = pack_iq_word((int16_t)ii, (int16_t)qq);
		out_iq[w++] = pack_iq_word((int16_t)ii, (int16_t)qq);
	}

	for (uint32_t pad = 0u; pad < BLE_EXADV_POST_PAD_WORDS; pad++)
		out_iq[w++] = 0u;

	*iq_word_count = w;

	return 0;
}

static int32_t build_control_primary(uint16_t did, uint32_t aux_offset_us,
				     uint32_t *iq_word_count)
{
	uint32_t unit_us = aux_offset_us % 30u == 0u && aux_offset_us / 30u <= 8191u ?
		30u : 300u;
	uint32_t offset = aux_offset_us / unit_us;
	uint8_t *pdu = g_control_primary_pdu;
	static const uint8_t initial_pdu[9] = {
		BLE_PDU_TYPE_ADV_EXT_IND, 7u, 6u,
		BLE_EXT_HDR_FLAG_ADI | BLE_EXT_HDR_FLAG_AUX_PTR,
		0u, 0u,
		0x03u, 0xE8u, 0x03u,
	};
	uint8_t raw[sizeof(g_control_primary_pdu) + BLE_EXADV_CRC_LEN];
	uint8_t ll[BLE_EXADV_PREAMBLE_AND_AA_LEN + sizeof(raw)];
	uint8_t crc[BLE_EXADV_CRC_LEN];

	if (!offset || offset > 8191u || aux_offset_us % unit_us)
		return -1;
	memcpy(pdu, initial_pdu, sizeof(g_control_primary_pdu));
	pdu[4] = (uint8_t)did;
	pdu[5] = (uint8_t)(did >> 8);
	pdu[6] = 0x03u | (unit_us == 300u ? 0x80u : 0u);
	pdu[7] = (uint8_t)offset;
	pdu[8] = (uint8_t)(offset >> 8);
	bt_crc24_adv(pdu, sizeof(g_control_primary_pdu), crc);
	memcpy(raw, pdu, sizeof(g_control_primary_pdu));
	memcpy(&raw[sizeof(g_control_primary_pdu)], crc, sizeof(crc));
	memcpy(ll, g_ble_preamble_and_aa, sizeof(g_ble_preamble_and_aa));
	bt_whiten(raw, sizeof(raw), BLE_EXADV_DEFAULT_CHANNEL,
		  &ll[sizeof(g_ble_preamble_and_aa)]);
	return build_iq_from_ll_payload(ll, sizeof(ll),
					g_control_primary_iq_words,
					BLE_EXADV_PRIMARY_IQ_WORDS,
					iq_word_count);
}

static int32_t build_control_mode_impl(
	const struct b2z_control_packet *packet, uint8_t rf_mode,
	uint8_t capacity, uint32_t ble_extra, uint32_t ieee_extra,
	uint32_t aux_offset_us, uint8_t thesis_mode)
{
	uint8_t whitening_channel = rf_mode != B2Z_CONTROL_RF_SAME_CHANNEL ?
		3u : BLE_EXADV_DEFAULT_CHANNEL;
	uint8_t zigbee_record[BLE_EXADV_SECONDARY_GEN_MAX_PAYLOAD_BYTES];
	uint32_t ble_len = capacity >= 2u ? 26u + ble_extra : capacity ? 36u + ble_extra : 35u;
	uint32_t ieee_len = capacity >= 2u ? 26u + ieee_extra : capacity ? 36u + ieee_extra : 35u;
	uint32_t frame_len = 0u;
	uint32_t bluebee_len;
	uint32_t bluebee_start = 0u;
	uint32_t adv_data_len = 0u;
	uint32_t pdu_len = 0u;
	uint32_t ll_payload_len = 0u;
	uint32_t iq_word_count = 0u;
	uint32_t primary_iq_word_count = 0u;
	uint32_t ieee_iq_word_count = 0u;
	uint8_t pure = thesis_mode == B2Z_THESIS_PURE;
	uint8_t ieee_only = pure || thesis_mode == B2Z_THESIS_CARRIED;
	uint8_t builds_ble = !pure && capacity != 3u && capacity != 5u;
	uint8_t separate = rf_mode == B2Z_CONTROL_RF_SEPARATE_CH3 || pure;
	uint16_t did;
	uint64_t total_start = timing_now();
	uint64_t stage_start = total_start;
	uint64_t stage_end;
	uint32_t frame_time_us;
	uint32_t mapping_time_us;
	uint32_t gfsk_time_us;

	if (!packet ||
	    (capacity && (b2z_capacity_budget(ble_extra, ieee_extra) < 0 ||
	                  (rf_mode != B2Z_CONTROL_RF_STANDARD_CH3 &&
	                   rf_mode != B2Z_CONTROL_RF_SEPARATE_CH3))) ||
	    (rf_mode != B2Z_CONTROL_RF_SAME_CHANNEL &&
	     rf_mode != B2Z_CONTROL_RF_STANDARD_CH3 &&
	     rf_mode != B2Z_CONTROL_RF_SEPARATE_CH3) ||
	    (!ieee_only && build_control_record(g_ble_control_record, packet,
				 packet->ble_target, packet->ble_opcode,
				 packet->ble_arg) < 0) ||
	    build_control_record(zigbee_record, packet,
				 packet->zigbee_target, packet->zigbee_opcode,
				 packet->zigbee_arg) < 0)
		return -1;
	if (ieee_only)
		ble_len = 0u;
	if (capacity >= 4u) {
		if ((!ieee_only && uc1_record(g_ble_control_record, packet, ble_extra, 1u) < 0) ||
		    uc1_record(zigbee_record, packet, ieee_extra, 2u) < 0) return -1;
	} else if (capacity >= 2u) {
		if (compact_record(g_ble_control_record, packet, ble_extra, 1u) < 0 ||
		    compact_record(zigbee_record, packet, ieee_extra, 2u) < 0) return -1;
	} else if (capacity) {
		extend_capacity_record(g_ble_control_record, packet, ble_extra, 1u);
		extend_capacity_record(zigbee_record, packet, ieee_extra, 2u);
	}
	if (build_zigbee_frame(zigbee_record, ieee_len, &frame_len) < 0)
		return -1;
	stage_end = timing_now();
	frame_time_us = timing_elapsed_us(stage_start, stage_end);
	stage_start = stage_end;
	bluebee_len = build_bluebee_bytes(frame_len);
	if (bluebee_len != 4u * (ieee_len + 8u))
		return -1;
	did = (uint16_t)(packet->slot_index & 0x0FFFu);
	if (!pure) {
		uint32_t secondary_mapped_len = separate ? 0u : bluebee_len;

		if (build_control_adv_data(secondary_mapped_len, ble_len, &bluebee_start, &adv_data_len) < 0 ||
		    build_secondary_ll_payload(adv_data_len, bluebee_start,
					       secondary_mapped_len, did,
					       BLE_EXT_ADV_MODE_NONCONN_NONSCAN,
					       whitening_channel, &pdu_len, &ll_payload_len) < 0 ||
		    pdu_len != 19u + ble_len + secondary_mapped_len)
			return -1;
	}
	stage_end = timing_now();
	mapping_time_us = timing_elapsed_us(stage_start, stage_end);
	stage_start = stage_end;
	if (!aux_offset_us && !pure)
		aux_offset_us = rf_mode != B2Z_CONTROL_RF_SAME_CHANNEL ?
			B2Z_CONTROL_STANDARD_AUX_OFFSET_US : B2Z_CONTROL_DIAGNOSTIC_AUX_OFFSET_US;
	if ((builds_ble && build_iq_from_ll_payload(g_ll_payload, ll_payload_len,
				     g_iq_words, BLE_EXADV_MAX_IQ_WORDS,
				     &iq_word_count) < 0) ||
	    (builds_ble && build_control_primary(did, aux_offset_us, &primary_iq_word_count) < 0) ||
	    (separate && build_iq_from_ll_payload(g_bluebee_bytes, bluebee_len,
		 g_ieee_iq_words, BLE_EXADV_MAX_IQ_WORDS, &ieee_iq_word_count) < 0))
		return -1;
	stage_end = timing_now();
	gfsk_time_us = timing_elapsed_us(stage_start, stage_end);

	memset(&g_meta, 0, sizeof(g_meta));
	g_meta.zigbee_payload = g_zigbee_payload;
	g_meta.zigbee_payload_len = ieee_len;
	g_meta.zigbee_frame = g_zigbee_frame;
	g_meta.zigbee_frame_len = frame_len;
	g_meta.bluebee_bytes = g_bluebee_bytes;
	g_meta.bluebee_byte_count = bluebee_len;
	g_meta.adv_data = pure ? NULL : g_adv_data;
	g_meta.adv_data_len = adv_data_len;
	g_meta.pdu = pure ? NULL : g_pdu;
	g_meta.pdu_len = pdu_len;
	g_meta.crc = pure ? NULL : g_crc;
	g_meta.crc_len = pure ? 0u : sizeof(g_crc);
	g_meta.ll_payload = pure ? NULL : g_ll_payload;
	g_meta.ll_payload_len = ll_payload_len;
	g_meta.iq_words = pure ? NULL : g_iq_words;
	g_meta.iq_word_count = iq_word_count;
	g_meta.iq_byte_count = iq_word_count * sizeof(uint32_t);
	g_meta.air_us = ll_payload_len * 8u;
	g_meta.post_pad_us = BLE_EXADV_POST_PAD_US;
	g_meta.frame_time_us = frame_time_us;
	g_meta.mapping_time_us = mapping_time_us;
	g_meta.gfsk_time_us = gfsk_time_us;
	g_meta.total_time_us = timing_elapsed_us(total_start, stage_end);
	g_meta.whitening_channel = whitening_channel;
	g_meta.tx_lo_hz = rf_mode != B2Z_CONTROL_RF_SAME_CHANNEL ?
		B2Z_CONTROL_SECONDARY_CH3_TX_LO_HZ :
		BLE_EXADV_SECONDARY_GEN_TX_LO_HZ;
	g_meta.ble_control_record = ieee_only ? NULL : g_ble_control_record;
	g_meta.ble_control_record_len = ble_len;
	g_meta.primary_iq_words = pure ? NULL : g_control_primary_iq_words;
	g_meta.primary_iq_byte_count =
		primary_iq_word_count * sizeof(uint32_t);
	g_meta.primary_air_us = pure ? 0u : 136u;
	g_meta.aux_ptr_channel = pure ? 0u : 3u;
	g_meta.aux_offset_us = aux_offset_us;
	g_meta.rf_mode = rf_mode;
	g_meta.primary_pdu = pure ? NULL : g_control_primary_pdu;
	g_meta.primary_pdu_len = pure ? 0u : sizeof(g_control_primary_pdu);
	g_meta.ieee_iq_words = separate ? g_ieee_iq_words : NULL;
	g_meta.ieee_iq_byte_count = ieee_iq_word_count * sizeof(uint32_t);
	g_meta.ieee_air_us = separate ? bluebee_len * 8u : 0u;
	return 0;
}

/* LC buffers remain valid until the next build; all fragments are prepared
 * before the first transmission. No BLE reconstruction feeds the IEEE path. */
static uint32_t g_compact_iq[5][24000] __attribute__((aligned(32)));
static struct b2z_compact_meta g_compact;
const struct b2z_compact_meta *b2z_compact_get_meta(void) { return &g_compact; }
static int32_t compact_build_impl(const struct b2z_control_packet *p, uint32_t b,
                        uint32_t z, uint8_t mode, uint8_t unified)
{
 uint8_t legacy=mode==3u;
 if (mode<1u || mode>3u || b2z_capacity_budget(b,z)<0) return -1;
 if (build_control_mode_impl(p, mode==1u ? 1u : 2u,
     unified ? (legacy ? 5u : 4u) : (legacy ? 3u : 2u),b,z,0u,0u)<0) return -1;
 memset(&g_compact,0,sizeof(g_compact));
 if (!legacy) return 0;
 uint32_t length=26u+b, chunk_size=unified ? 12u : 17u;
 uint32_t count=length<=27u ? 1u : (length+chunk_size-1u)/chunk_size;
 g_compact.ble_count=count;
 for (uint32_t i=0;i<count;i++) {
  uint8_t data[27], pdu[39], raw[42], ll[47];
  uint32_t n=length;
  if (length<=27u) memcpy(data,g_ble_control_record,n);
  else {
   uint32_t chunk=length-i*chunk_size; if(chunk>chunk_size)chunk=chunk_size;
   uint32_t header=unified ? 15u : 10u;
   if(unified) {
    data[0]=0xC3;data[1]=1;put_le16(data+2,p->run_id);
    put_le32(data+4,p->slot_index);put_le32(data+8,p->command_id);
    data[12]=i;data[13]=count;data[14]=length;
   } else {
    data[0]=0xC2;put_le16(data+1,p->run_id);put_le32(data+3,p->command_id);
    data[7]=i;data[8]=count;data[9]=length;
   }
   memcpy(data+header,g_ble_control_record+i*chunk_size,chunk);n=header+chunk;
  }
  pdu[0]=0x42; /* ADV_NONCONN_IND, random AdvA */
  pdu[1]=10u+n;
  for(uint32_t a=0;a<6u;a++)pdu[2+a]=g_default_mac[5u-a];
  pdu[8]=3u+n;pdu[9]=0xFF;pdu[10]=pdu[11]=0xFF;
  memcpy(pdu+12,data,n);
  memcpy(raw,pdu,12u+n);bt_crc24_adv(pdu,12u+n,raw+12u+n);
  memcpy(ll,g_ble_preamble_and_aa,5);bt_whiten(raw,15u+n,39,ll+5);
  uint32_t words=0;
  if(build_iq_from_ll_payload(ll,20u+n,g_compact_iq[i],24000,&words)<0)return -1;
  g_compact.iq[i]=g_compact_iq[i];g_compact.iq_bytes[i]=words*4u;
  g_compact.air_us[i]=(20u+n)*8u;
 }
 return 0;
}

int32_t b2z_compact_build(const struct b2z_control_packet *p, uint32_t b,
                        uint32_t z, uint8_t legacy)
{
 if(legacy>1u)return -1;
 return compact_build_impl(p,b,z,legacy ? 3u : 1u,0u);
}
int32_t b2z_uc1_build(const struct b2z_control_packet *p, uint32_t b,
                    uint32_t z, uint8_t mode)
{
 return compact_build_impl(p,b,z,mode,1u);
}

int32_t b2z_thesis_build(const struct b2z_control_packet *packet, uint32_t b,
                         uint32_t z, uint8_t mode, uint32_t aux_offset_us)
{
	uint8_t rf_mode = mode == 2u ? B2Z_CONTROL_RF_SEPARATE_CH3 :
		B2Z_CONTROL_RF_STANDARD_CH3;

	switch (mode) {
	case 3u:
		return aux_offset_us ? -1 : b2z_uc1_build(packet, b, z, mode);
	case B2Z_THESIS_PURE:
		if (b || aux_offset_us)
			return -1;
		break;
	case B2Z_THESIS_CARRIED:
		if (b)
			return -1;
		/* Fall through to the primary/secondary offset check. */
	case 1u:
	case 2u:
		if (!aux_offset_us)
			return -1;
		break;
	default:
		return -1;
	}
	return build_control_mode_impl(packet, rf_mode, 4u, b, z, aux_offset_us, mode);
}

int32_t ble_exadv_secondary_gen_build_control_mode(
	const struct b2z_control_packet *packet, uint8_t rf_mode)
{
	return build_control_mode_impl(packet, rf_mode, 0u, 0u, 0u, 0u, 0u);
}

/* Both comparison arms retain the joint capacity domain. */
int32_t b2z_capacity_pdu_budget(uint32_t ble_extra, uint32_t ieee_extra,
                              uint8_t rf_mode)
{
	int32_t joint = b2z_capacity_budget(ble_extra, ieee_extra);

	if (joint < 0)
		return -1;
	if (rf_mode == B2Z_CONTROL_RF_STANDARD_CH3)
		return joint;
	if (rf_mode == B2Z_CONTROL_RF_SEPARATE_CH3)
		return 53u + ble_extra;
	return -1;
}

int32_t ble_exadv_secondary_gen_build_capacity_mode(
	const struct b2z_control_packet *packet, uint32_t ble_extra,
	uint32_t ieee_extra, uint8_t rf_mode)
{
	return build_control_mode_impl(packet, rf_mode, 1u, ble_extra, ieee_extra, 0u, 0u);
}

int32_t ble_exadv_secondary_gen_build_capacity(
	const struct b2z_control_packet *packet, uint32_t ble_extra, uint32_t ieee_extra)
{
	return build_control_mode_impl(packet, B2Z_CONTROL_RF_STANDARD_CH3,
	                              1u, ble_extra, ieee_extra, 0u, 0u);
}

int32_t ble_exadv_secondary_gen_build_control(
	const struct b2z_control_packet *packet)
{
	return ble_exadv_secondary_gen_build_control_mode(
		packet, B2Z_CONTROL_RF_SAME_CHANNEL);
}

int32_t ble_exadv_secondary_gen_build_payload(const uint8_t *payload,
					      uint32_t payload_len)
{
	uint32_t bluebee_start = 0u;
	uint32_t frame_len = 0u;
	uint32_t bluebee_byte_count;
	uint32_t adv_data_len = 0u;
	uint32_t pdu_len = 0u;
	uint32_t ll_payload_len = 0u;
	uint32_t iq_word_count = 0u;
	uint64_t total_start = timing_now();
	uint64_t stage_start = total_start;
	uint64_t stage_end;
	uint32_t frame_time_us;
	uint32_t mapping_time_us;
	uint32_t gfsk_time_us;

	memset(&g_meta, 0, sizeof(g_meta));
	if (build_zigbee_frame(payload, payload_len, &frame_len) < 0)
		return -1;
	stage_end = timing_now();
	frame_time_us = timing_elapsed_us(stage_start, stage_end);
	stage_start = stage_end;
	bluebee_byte_count = build_bluebee_bytes(frame_len);

	if (build_adv_data(bluebee_byte_count, &bluebee_start,
			   &adv_data_len) < 0)
		return -1;
	if (build_secondary_ll_payload(adv_data_len, bluebee_start,
				       bluebee_byte_count, 0x0DC8u,
				       BLE_EXT_ADV_MODE_CONNECTABLE,
				       BLE_EXADV_DEFAULT_CHANNEL, &pdu_len,
				       &ll_payload_len) < 0)
		return -1;
	stage_end = timing_now();
	mapping_time_us = timing_elapsed_us(stage_start, stage_end);
	stage_start = stage_end;
	if (build_iq_from_ll_payload(g_ll_payload, ll_payload_len,
				     g_iq_words, BLE_EXADV_MAX_IQ_WORDS,
				     &iq_word_count) < 0)
		return -1;
	stage_end = timing_now();
	gfsk_time_us = timing_elapsed_us(stage_start, stage_end);

	g_meta.zigbee_payload = g_zigbee_payload;
	g_meta.zigbee_payload_len = payload_len;
	g_meta.zigbee_frame = g_zigbee_frame;
	g_meta.zigbee_frame_len = frame_len;
	g_meta.bluebee_bytes = g_bluebee_bytes;
	g_meta.bluebee_byte_count = bluebee_byte_count;
	g_meta.adv_data = g_adv_data;
	g_meta.adv_data_len = adv_data_len;
	g_meta.pdu = g_pdu;
	g_meta.pdu_len = pdu_len;
	g_meta.crc = g_crc;
	g_meta.crc_len = sizeof(g_crc);
	g_meta.ll_payload = g_ll_payload;
	g_meta.ll_payload_len = ll_payload_len;
	g_meta.iq_words = g_iq_words;
	g_meta.iq_word_count = iq_word_count;
	g_meta.iq_byte_count = iq_word_count * sizeof(uint32_t);
	g_meta.air_us = ll_payload_len * 8u;
	g_meta.post_pad_us = BLE_EXADV_POST_PAD_US;
	g_meta.frame_time_us = frame_time_us;
	g_meta.mapping_time_us = mapping_time_us;
	g_meta.gfsk_time_us = gfsk_time_us;
	g_meta.total_time_us = timing_elapsed_us(total_start, stage_end);
	g_meta.whitening_channel = BLE_EXADV_DEFAULT_CHANNEL;
	g_meta.tx_lo_hz = BLE_EXADV_SECONDARY_GEN_TX_LO_HZ;

	return 0;
}

int32_t ble_exadv_secondary_gen_build_default(void)
{
	return ble_exadv_secondary_gen_build_payload(
		g_default_zigbee_payload, sizeof(g_default_zigbee_payload));
}

const struct ble_exadv_secondary_gen_meta *
ble_exadv_secondary_gen_get_last_meta(void)
{
	return &g_meta;
}
