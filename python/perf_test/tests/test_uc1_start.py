"""Run the real serial parser and pre-arm validation without an RTOS/RF."""
from pathlib import Path
import json
import subprocess
import tempfile
import unittest

from python.control_match.thesis_config import generate

ROOT=Path(__file__).resolve().parents[3]

class UC1StartTests(unittest.TestCase):
    def test_slot_guard_blocks_late_dma_without_changing_legacy(self):
        source=(ROOT/'app_FreeRTOS/app/bluebee_perf.c').read_text()
        a=source.index('static int32_t b2z_burst_start_impl(')
        impl=source[a:source.index('static int32_t b2z_burst_start(',a)]
        code=r"""
#include <stdint.h>
#include <stdbool.h>
#include <assert.h>
#define BLUEBEE_PERF_DMA_MARGIN_US 5000u
#define B2Z_SLOT_DEADLINE_MISS 32u
#define N3_CALL 0
struct b2z_burst_observation { uint32_t air_us,pad_us,attempted,submit_before_us,started,submit_after_us; };
static struct { struct { uint32_t uc1,interval_us; } config;
 struct { uint32_t deadline_miss; } counters; } g_perf;
static struct b2z_burst_observation obs;
static uint32_t now_us,submits,flags;
static struct b2z_burst_observation *b2z_burst(uint32_t s,uint32_t k){return &obs;}
static uint32_t b2z_observation_us(void){return now_us;}
static void b2z_plan_slot_flag(uint32_t s,uint8_t f){flags|=f;}
static void bluebee_perf_count(uint32_t *n){++*n;}
static void *b2z_trace_for(uint32_t s,uint32_t k){return 0;}
static void b2z_trace_mark(void *t,int a,int b,int c){}
static int32_t bluebee_perf_dma_start_traced(const uint32_t *iq,uint32_t n,void *t,bool cache){++submits;return 0;}
"""+impl+r"""
int main(void){
 g_perf.config.uc1=1;g_perf.config.interval_us=500000;
 obs.air_us=400;obs.pad_us=20;now_us=1490000;
 assert(b2z_burst_start_impl(2,0,0,4,false)==0 && submits==1);
 now_us=1495000;
 assert(b2z_burst_start_impl(2,1,0,4,false)<0 && submits==1);
 assert(flags==B2Z_SLOT_DEADLINE_MISS && g_perf.counters.deadline_miss==1);
 g_perf.config.uc1=0;
 assert(b2z_burst_start_impl(2,1,0,4,false)==0 && submits==2);
 return 0;
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);(p/'check.c').write_text(code)
            subprocess.run(['cc','-std=c99',str(p/'check.c'),'-o',str(p/'check')],check=True,capture_output=True)
            subprocess.run([str(p/'check')],check=True)

    def test_arguments_and_prearm_schedule(self):
        app=ROOT/'app_FreeRTOS/app'
        source=(app/'bluebee_perf.c').read_text()
        structs=source[source.index('struct b2z_plan_entry {'):source.index('struct bluebee_perf_counters {')]
        a=source.index('static uint8_t bluebee_perf_is_line_end(')
        parser=source[a:source.index('\n}',a)+2]+'\n'+source[source.index('static int32_t bluebee_perf_parse_args('):source.index('static void bluebee_perf_print_start_usage(')]
        start=source.index('static int32_t b2z_plan_start_internal(')
        body=source[start:source.index('\n\ttaskENTER_CRITICAL();',start)]
        tasks=source[source.index('static const struct b2z_plan_entry *b2z_entry_at('):
                     source.index('static void b2z_plan_slot_flag(')]
        thesis=source[source.index('static const char *b2z_thesis_configure('):start]
        body=tasks+thesis+body
        body=body.replace('static int32_t b2z_plan_start_internal(const char *args, uint8_t capacity)',
                          'static int32_t validate(const char *args, uint8_t capacity, struct bluebee_perf_config *out)')
        body+='\n *out=config;return 0;\n}\n'
        prefix='''#include <stdint.h>
#include <string.h>
#include <assert.h>
#include "ble_exadv_secondary_gen.h"
#define B2Z_PLAN_MAX_ENTRIES 16
#define B2Z_PLAN_MAX_SLOTS 1024
#define BLUEBEE_PERF_MAX_ARGS 16
#define B2Z_THESIS_ARGS 16
#define B2Z_THESIS_PLAN 5
#define B2Z_THESIS_FIRST_SLOT 10
#define configTICK_RATE_HZ 1000u
#define BLUEBEE_PERF_DMA_MARGIN_US 5000u
#define B2Z_STANDARD_MIN_PERIOD_MS 500
#define console_print(...) ((void)0)
enum bluebee_perf_test { BLUEBEE_PERF_TEST_CONTROL };
'''
        main='''
int main(void) {
 struct bluebee_perf_config c;
 assert(validate("2701 500 100 26 0 1 1 6000 0",4,&c)==0);
 assert(c.uc1 && c.uc1_k==3 && c.uc1_tasks==100 && c.expected_packets==610 && c.capacity==2 && c.control_rf_mode==1 && !c.uc1_diag_lc_ch3);
 assert(validate("2701 500 100 26 0 2 1 6000 0",4,&c)==0 && c.control_rf_mode==2 && c.uc1_k==3 && !c.uc1_diag_lc_ch3);
 assert(validate("2701 500 100 26 0 3 1 6000 0",4,&c)==0 && c.capacity==3 && c.uc1_k==2 && !c.uc1_diag_lc_ch3);
 assert(validate("2701 500 100 0 0 3 1 6000 0",4,&c)==0 && c.uc1_k==4 && !c.uc1_diag_lc_ch3);
 assert(validate("2800 500 10 26 0 4 1 6000 0",4,&c)==0 && c.uc1 && c.capacity==3 && c.uc1_diag_lc_ch3==1 && c.uc1_k==2 && c.expected_packets==70 && c.control_rf_mode==2);
 assert(validate("2803 500 100 26 0 4 1 6000 0",4,&c)==0 && c.capacity==3 && c.uc1_diag_lc_ch3==1 && c.uc1_k==2 && c.expected_packets==610);
 assert(validate("2803 500 100 0 0 4 1 6000 0",4,&c)==0 && c.capacity==3 && c.uc1_diag_lc_ch3==1 && c.uc1_k==4);
 assert(validate("2701 500 6 26 0 1 0 3 1",4,&c)==0 && c.uc1_profile && c.expected_packets==300);
 const char *bad[]={
 "0 500 100 0 0 1 0 1 0", "65536 500 100 0 0 1 0 1 0",
 "2701 499 100 0 0 1 0 1 0", "2701 500 170 0 0 1 0 1 0",
 "2701 1000 100 0 0 1 0 1 0", "2701 500 0 0 0 1 0 1 0",
 "2701 500 100 3 6 1 0 1 0", "2701 500 100 256 0 1 0 1 0",
 "2701 500 100 0 0 5 0 1 0", "2701 500 100 0 0 257 0 1 0",
 "2701 500 100 0 0 1 2 1 0",
 "2701 500 100 0 0 1 0 5 0", "2701 500 100 0 0 1 0 0 0",
 "2701 500 100 0 0 1 1 1647 0", "2701 500 100 0 0 1 1 100000 0",
 "2701 500 6 0 0 3 0 3 1", "2701 500 6 0 0 4 0 3 1",
 "2701 500 6 0 0 1 1 6000 1",
 "2701 500 6 0 0 1 0 3 2", "2701 500 6 0 0 1 0 3",
 "2701 500 6 0 0 1 0 3 1 1", "2701 5e2 6 0 0 1 0 3 1",
 "2701 500 6 0 0 1 -1 3 1", "2701 500 6 0 0 1 0 4294967296 1"};
 for(unsigned i=0;i<sizeof(bad)/sizeof(bad[0]);i++)assert(validate(bad[i],4,&c)<0);
 /* Original C1/C2 and capacity argument domains still accepted. */
 assert(validate("2411 500 100 26 0 2",2,&c)==0 && !c.uc1 && c.capacity==3);
 assert(validate("2401 500 100 2 6 1",1,&c)==0 && !c.uc1 && c.capacity==1);
 return 0;
}
'''
        vectors = [
            dict(mode="pure", task_spacing_slots=1, period_ms=8),
            dict(mode="carried", period_ms=50, aux_offset_us=30000),
            dict(mode="JC", ble_extra=2, ieee_extra=6, policy="budget", value=6000),
            dict(mode="SC", period_ms=50, aux_offset_us=30000),
            dict(mode="LC", ble_extra=26, period_ms=50, value=2),
            dict(mode="JC", profile="sparse", tasks=2, value=2,
                 beacon_start_slot=2, beacon_interval_slots=3, run_budget_us=20000),
        ]
        assertions = []
        for kwargs in vectors:
            cfg = generate(3013, **kwargs)
            command = cfg["board_command"].split(" ", 1)[1]
            assertions.append(f"assert(validate({json.dumps(command)}, B2Z_THESIS_PLAN, &c)==0);")
            fields = dict(expected_packets=cfg["planned_slots"], uc1_k=cfg["k"],
                          thesis_mode=cfg["board"]["mode_code"], thesis_aux_us=cfg["board"]["aux_offset_us"],
                          thesis_cost_us=cfg["cost_per_attempt_us"], thesis_planned_us=cfg["planned_waveform_us"],
                          beacon_candidates=cfg["beacon_candidates"], beacon_skipped=cfg["beacon_skipped"])
            assertions += [f"assert(c.{key}=={value}u);" for key, value in fields.items()]
            for row in cfg["slots"]:
                slot = row["slot"]
                assertions += ["{ struct b2z_plan_entry scratch;",
                               f"const struct b2z_plan_entry *e=b2z_plan_entry_for_slot(&c,{slot}u,&scratch);",
                               f"assert(b2z_thesis_beacon_candidate(&c,{slot}u)=={int(row['beacon_candidate'])});"]
                if row["kind"] == "silent":
                    assertions.append("assert(e==NULL);")
                else:
                    assertions.append(f"assert(e && e->packet.command_id=={row['command_id']}u);")
                    if row["kind"] == "command":
                        ref = slot * cfg["board"]["period_ms"]
                        valid = ref + row["valid_offset_ms"]
                        execute = ref + row["execute_offset_ms"]
                        assertions += [f"assert(e->packet.valid_until_ms=={valid}u);",
                                       f"assert(e->packet.execute_at_ms=={execute}u);"]
                    else:
                        assertions.append("assert(e->packet.valid_until_ms==0 && e->packet.execute_at_ms==0);")
                assertions.append("}")
        main = main.replace(" return 0;", "\n".join(assertions) + """
 assert(validate("3013 50 3 0 0 6 0 1 0 6 5 6 30001 0 0 0",B2Z_THESIS_PLAN,&c)<0);
 assert(validate("3013 300 3 0 0 6 0 1 0 6 5 6 300000 0 0 0",B2Z_THESIS_PLAN,&c)<0);
 assert(validate("3013 50 3 0 0 6 0 2 0 1 1 2 30000 0 0 0",B2Z_THESIS_PLAN,&c)<0);
 assert(validate("3013 500 6 0 0 1 0 2 1 6 5 6 300000 2 3 1",B2Z_THESIS_PLAN,&c)<0);
 assert(validate("3013 50 3 0 0 6 0 1 0 6 5 6 30000 0 0",B2Z_THESIS_PLAN,&c)<0);
 assert(validate("3013 50 3 0 0 6 0 1 0 6 5 6 30000 0 0 0 0",B2Z_THESIS_PLAN,&c)<0);
 return 0;""")
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);(p/'check.c').write_text(prefix+structs+parser+body+main)
            result=subprocess.run(['cc','-std=c99','-DCONFIG_H_',f'-I{app}',str(p/'check.c'),str(app/'ble_exadv_secondary_gen.c'),'-lm','-o',str(p/'check')],capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stderr)
            subprocess.run([str(p/'check')],check=True)

    def test_lc_ch3_send_retune_and_failure_restore(self):
        app=ROOT/'app_FreeRTOS/app'
        source=(app/'bluebee_perf.c').read_text()
        structs=source[source.index('struct b2z_plan_entry {'):source.index('struct bluebee_perf_time_stats {')]
        cap_obs=source[source.index('struct b2z_capacity_observation {'):source.index('static void b2z_plan_slot_flag(')]
        print_cfg=source[source.index('static const char *b2z_config_rf_mode_name('):source.index('static void b2z_print_plan_entries(')]
        send_lc=source[source.index('static int32_t b2z_send_compact_legacy('):source.index('static int32_t bluebee_perf_send_slot(')]
        send_slot=source[source.index('static int32_t bluebee_perf_send_slot('):
                         source.index('static void bluebee_perf_run(')]
        code='''#include <stdint.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdarg.h>
#include <string.h>
#include <assert.h>
#include "ble_exadv_secondary_gen.h"
#include "bluebee_gen.h"
#define B2Z_PLAN_MAX_ENTRIES 16
#define B2Z_PLAN_MAX_SLOTS 1024
#define BLUEBEE_PERF_DMA_MARGIN_US 5000u
#define B2Z_THESIS_FIRST_SLOT 10
#define B2Z_SLOT_GENERATED 0x01u
#define B2Z_SLOT_PRIMARY_STARTED 0x02u
#define B2Z_SLOT_PRIMARY_COMPLETED 0x04u
#define B2Z_SLOT_AUXPTR_DMA_MISS 0x80u
#define B2Z_AUXPTR_WINDOW_US 300u
#define BLUEBEE_PERF_PRIMARY_TIMEOUT_US 10000u
#define BLUEBEE_PERF_AUX_OFFSET_US 30000u
#define BLUEBEE_PERF_MAX_PAYLOAD 46u
#define taskENTER_CRITICAL() ((void)0)
#define taskEXIT_CRITICAL() ((void)0)
#define B2Z_SLOT_TX_STARTED 0x08u
#define B2Z_SLOT_TX_COMPLETED 0x10u
#define B2Z_SLOT_DMA_TIMEOUT 0x40u
typedef uint64_t XTime;
enum bluebee_perf_test { BLUEBEE_PERF_TEST_PURE, BLUEBEE_PERF_TEST_EXADV, BLUEBEE_PERF_TEST_CONTROL };
struct ad9361_rf_phy { int dummy; };
static struct ad9361_rf_phy phy_inst;
static struct ad9361_rf_phy *ad9361_phy = &phy_inst;
static char last_log[512];
static void console_print(const char *fmt, ...) {
 va_list ap; va_start(ap, fmt); vsnprintf(last_log, sizeof(last_log), fmt, ap); va_end(ap);
}
static const char *b2z_rf_mode_name(uint8_t m) {
 return m == 1u ? "standard_secondary_ch3" : "separate_secondary_ch3";
}
''' + structs + '''
static struct { struct bluebee_perf_config config; struct bluebee_perf_counters counters; XTime start_time; } g_perf;
''' + cap_obs + '''
static uint64_t active_lo_hz = BLUEBEE_GEN_TX_LO_HZ;
static uint64_t tune_history[16];
static uint32_t tune_at_burst[16];
static uint32_t tune_count;
static int fail_tune_call = -1;
static uint64_t burst_lo_hz[16];
static uint32_t burst_kinds[16];
static uint32_t burst_count;
static int fail_wait_kind = -1;
static uint8_t slot_flags;
static void reset_trace(void) {
 memset(&g_perf.counters, 0, sizeof(g_perf.counters));
 active_lo_hz = BLUEBEE_GEN_TX_LO_HZ;
 memset(tune_history, 0, sizeof(tune_history));
 memset(tune_at_burst, 0, sizeof(tune_at_burst));
 tune_count = 0; fail_tune_call = -1;
 memset(burst_lo_hz, 0, sizeof(burst_lo_hz));
 memset(burst_kinds, 0, sizeof(burst_kinds));
 burst_count = 0; fail_wait_kind = -1;
 slot_flags = 0; last_log[0] = 0;
}
static void bluebee_perf_count(uint32_t *n) { ++*n; }
static void b2z_plan_slot_flag(uint32_t slot, uint8_t flag) { (void)slot; slot_flags |= flag; }
static uint8_t bluebee_perf_stop_requested(void) { return 0u; }
static void XTime_GetTime(XTime *t) { *t = 1000u; }
static XTime bluebee_perf_ticks_from_us(uint32_t us) { return us; }
static int32_t bluebee_perf_wait_until(XTime target, uint8_t check_stop) { (void)target; (void)check_stop; return 0; }
static int32_t ad9361_set_tx_lo_freq(struct ad9361_rf_phy *phy, uint64_t hz) {
 (void)phy;
 uint32_t idx = tune_count++;
 tune_history[idx] = hz;
 tune_at_burst[idx] = burst_count;
 if ((int)idx == fail_tune_call) return -1;
 active_lo_hz = hz;
 return 0;
}
static void b2z_burst_prepare(uint32_t slot, uint32_t kind, uint32_t bytes, uint32_t air, uint32_t pad) {
 (void)slot; (void)kind; (void)bytes; (void)air; (void)pad;
}
static int32_t b2z_burst_start(uint32_t slot, uint32_t kind, const uint32_t *iq, uint32_t bytes) {
 (void)slot;
 assert(iq != NULL && bytes > 0u);
 burst_lo_hz[burst_count] = active_lo_hz;
 burst_kinds[burst_count] = kind;
 burst_count++;
 return 0;
}
static int32_t b2z_burst_wait(uint32_t slot, uint32_t kind, uint32_t timeout_us) {
 (void)slot; (void)timeout_us;
 return ((int)kind == fail_wait_kind) ? -1 : 0;
}
static uint32_t g_control_slot_late_us[1024], g_control_slot_aux_delta_us[1024];
static uint32_t g_control_slot_retune_us[1024];
static XTime g_n3_primary_anchor[1024];
static uint32_t ble_exadv_primary_iq_ch39[1];
#define BLE_EXADV_PRIMARY_IQ_CH39_WORDS 1u
enum { N3_GENERATE, N3_RETUNE_SECONDARY, N3_RETUNE_PRIMARY };
struct b2z_trace { uint32_t frame_us, mapping_us, gfsk_us; };
struct bluebee_perf_gen_timing { uint32_t frame_us, mapping_us, gfsk_us, total_us; };
static struct b2z_trace *b2z_trace_for(uint32_t slot, uint32_t kind) { return NULL; }
static void b2z_trace_mark(struct b2z_trace *trace, int phase, int state, int result) {}
static uint32_t bluebee_perf_ticks_to_us(XTime value) { return (uint32_t)value; }
static int32_t b2z_wait_aux_target(XTime value) { return 0; }
static int32_t bluebee_perf_dma_prepare_cache(const uint32_t *samples, uint32_t size,
                                              struct b2z_trace *trace) { return 0; }
static void bluebee_perf_record_timing(const struct bluebee_perf_gen_timing *timing) {}
static void bluebee_perf_build_payload(uint8_t *p, uint32_t n, uint16_t r, uint32_t s) { assert(0); }
static int32_t bluebee_perf_generate(enum bluebee_perf_test test, const uint8_t *p, uint32_t n,
        const uint32_t **iq, uint32_t *size, uint32_t *air, struct bluebee_perf_gen_timing *timing) {
    assert(0); return -1;
}
static int32_t b2z_burst_start_impl(uint32_t slot, uint32_t kind, const uint32_t *iq,
                                     uint32_t size, bool cache) {
    return b2z_burst_start(slot, kind, iq, size);
}
''' + print_cfg + send_lc + send_slot + '''
int main(void) {
 struct bluebee_perf_config c;
 memset(&c, 0, sizeof(c));
 c.run_id = 2803; c.control.period_ms = 500; c.uc1 = 1; c.uc1_profile = 0;
 c.uc1_tasks = 100; c.uc1_k = 2; c.uc1_budget = 6000; c.expected_packets = 610;
 c.ble_extra = 26; c.ieee_extra = 0; c.capacity = 3; c.control_rf_mode = 2;

 /* 1. Normal LC (mode=3): 5 BLE fragments @ 2480 MHz, IEEE @ 2410 MHz, restore @ 2480 MHz */
 c.uc1_diag_lc_ch3 = 0;
 assert(strcmp(b2z_config_rf_mode_name(&c), "legacy_separate_ch39") == 0);
 reset_trace();
 b2z_uc1_print_config(&c);
 assert(strstr(last_log, "mode=3 ") && strstr(last_log, "cost_per_attempt_us=2904 ") && strstr(last_log, "reference_epoch_offset_us=0 "));
 assert(b2z_send_compact_legacy(&c, 10u) == 0);
 assert(burst_count == 6u && tune_count == 2u);
 for (unsigned i = 0; i < 5u; i++) assert(burst_lo_hz[i] == BLUEBEE_GEN_TX_LO_HZ);
 assert(tune_at_burst[0] == 5u && tune_history[0] == B2Z_CONTROL_SECONDARY_CH3_TX_LO_HZ);
 assert(burst_lo_hz[5] == B2Z_CONTROL_SECONDARY_CH3_TX_LO_HZ);
 assert(tune_at_burst[1] == 6u && tune_history[1] == BLUEBEE_GEN_TX_LO_HZ && active_lo_hz == BLUEBEE_GEN_TX_LO_HZ);
 assert(g_perf.counters.retune_failure == 0u && g_perf.counters.tx_started == 1u && g_perf.counters.tx_completed == 1u);

 /* 2. Diagnostic LC_CH3 (mode=4): tune 2410 MHz BEFORE fragment0, hold across all 6 bursts, restore 2480 MHz */
 c.uc1_diag_lc_ch3 = 1;
 assert(strcmp(b2z_config_rf_mode_name(&c), "diagnostic_legacy_ch3_w39") == 0);
 reset_trace();
 b2z_uc1_print_config(&c);
 assert(strstr(last_log, "mode=4 ") && strstr(last_log, "cost_per_attempt_us=2904 ") &&
        strstr(last_log, "marker_offset_us=0 marker_offset_valid=0 reference_epoch_offset_us=0 "));
 assert(b2z_send_compact_legacy(&c, 10u) == 0);
 assert(burst_count == 6u && tune_count == 2u);
 assert(tune_at_burst[0] == 0u && tune_history[0] == B2Z_CONTROL_SECONDARY_CH3_TX_LO_HZ);
 for (unsigned i = 0; i < 6u; i++) assert(burst_lo_hz[i] == B2Z_CONTROL_SECONDARY_CH3_TX_LO_HZ);
 assert(tune_at_burst[1] == 6u && tune_history[1] == BLUEBEE_GEN_TX_LO_HZ && active_lo_hz == BLUEBEE_GEN_TX_LO_HZ);
 assert(g_perf.counters.retune_failure == 0u && g_perf.counters.tx_started == 1u && g_perf.counters.tx_completed == 1u);

 /* 3. Initial 2410 MHz retune failure in LC_CH3: zero bursts, retune_failure=1, restore still called, returns -1 */
 reset_trace();
 fail_tune_call = 0;
 assert(b2z_send_compact_legacy(&c, 10u) < 0);
 assert(burst_count == 0u && tune_count == 2u && g_perf.counters.retune_failure == 1u);
 assert(tune_history[0] == B2Z_CONTROL_SECONDARY_CH3_TX_LO_HZ && tune_history[1] == BLUEBEE_GEN_TX_LO_HZ);

 /* 4. Mid-slot DMA timeout at fragment2 (kind=2) in LC_CH3: aborts remaining bursts and restores 2480 MHz */
 reset_trace();
 fail_wait_kind = 2;
 assert(b2z_send_compact_legacy(&c, 10u) < 0);
 assert(burst_count == 3u && tune_count == 2u);
 assert(g_perf.counters.dma_timeout == 1u && (slot_flags & B2Z_SLOT_DMA_TIMEOUT) != 0u && g_perf.counters.tx_completed == 0u);
 assert(tune_history[1] == BLUEBEE_GEN_TX_LO_HZ && active_lo_hz == BLUEBEE_GEN_TX_LO_HZ);

 /* 5. Restore 2480 MHz retune failure after all 6 bursts complete: flags retune_failure and returns -1 */
 reset_trace();
 fail_tune_call = 1;
 assert(b2z_send_compact_legacy(&c, 10u) < 0);
 assert(burst_count == 6u && tune_count == 2u && g_perf.counters.retune_failure == 1u);

 c.test = BLUEBEE_PERF_TEST_CONTROL;
 c.planned = 1u;
 c.ble_extra = 0u; c.uc1_tasks = 2u; c.uc1_k = 1u;
 c.task_spacing = 6u; c.valid_slots = 5u; c.execute_slots = 6u;
 c.expected_packets = 22u; c.interval_us = 500000u;
 c.capacity = 2u; c.uc1_diag_lc_ch3 = 0u;
 const uint8_t modes[] = { B2Z_THESIS_PURE, B2Z_THESIS_CARRIED, 1u, 2u };
 const uint32_t costs[] = { 1088u, 1440u, 1648u, 1648u };
 for (uint32_t i = 0; i < 4; i++) {
     reset_trace();
     c.thesis_mode = modes[i]; c.thesis_cost_us = costs[i];
     c.thesis_aux_us = i ? 30000u : 0u;
     c.control_rf_mode = i == 3 ? 2u : 1u;
     if (!i) active_lo_hz = B2Z_CONTROL_SECONDARY_CH3_TX_LO_HZ; /* Set at run start. */
     assert(bluebee_perf_send_slot(&c, 9u) == 0 && burst_count == 0u);
     assert(bluebee_perf_send_slot(&c, 10u) == 0);
     assert(burst_count == (i == 0 ? 1u : i == 3 ? 3u : 2u));
     assert(burst_kinds[0] == 0u);
     assert(burst_lo_hz[0] == (i ? BLUEBEE_GEN_TX_LO_HZ : B2Z_CONTROL_SECONDARY_CH3_TX_LO_HZ));
     assert(tune_count == (i ? 2u : 0u));
     if (i) assert(burst_lo_hz[1] == B2Z_CONTROL_SECONDARY_CH3_TX_LO_HZ);
     assert(g_perf.counters.primary_completed == (i != 0u));
     assert(g_perf.counters.tx_completed == 1u);
 }
 reset_trace();
 fail_wait_kind = 1;
 assert(bluebee_perf_send_slot(&c, 10u) < 0);
 assert(burst_count == 2u && tune_count == 2u && active_lo_hz == BLUEBEE_GEN_TX_LO_HZ);
 assert(g_perf.counters.dma_timeout == 1u);
 return 0;
}
'''
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);(p/'check_lc_ch3.c').write_text(code)
            result=subprocess.run(['cc','-std=c99','-DCONFIG_H_',f'-I{app}',str(p/'check_lc_ch3.c'),str(app/'ble_exadv_secondary_gen.c'),'-lm','-o',str(p/'check_lc_ch3')],capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stderr)
            subprocess.run([str(p/'check_lc_ch3')],check=True)
