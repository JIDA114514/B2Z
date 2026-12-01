"""Run the real serial parser and pre-arm validation without an RTOS/RF."""
from pathlib import Path
import subprocess
import tempfile
import unittest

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
        body=body.replace('static int32_t b2z_plan_start_internal(const char *args, uint8_t capacity)',
                          'static int32_t validate(const char *args, uint8_t capacity, struct bluebee_perf_config *out)')
        body+='\n *out=config;return 0;\n}\n'
        prefix='''#include <stdint.h>
#include <string.h>
#include <assert.h>
#include "ble_exadv_secondary_gen.h"
#define B2Z_PLAN_MAX_ENTRIES 16
#define B2Z_PLAN_MAX_SLOTS 1024
#define BLUEBEE_PERF_MAX_ARGS 13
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
        print_cfg=source[source.index('static const char *b2z_config_rf_mode_name('):source.index('static void b2z_plan_print_stats(')]
        send_lc=source[source.index('static int32_t b2z_send_compact_legacy('):source.index('static int32_t bluebee_perf_send_slot(')]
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
#define B2Z_SLOT_GENERATED 0x01u
#define B2Z_SLOT_TX_STARTED 0x08u
#define B2Z_SLOT_TX_COMPLETED 0x10u
#define B2Z_SLOT_DMA_TIMEOUT 0x40u
typedef uint64_t XTime;
enum bluebee_perf_test { BLUEBEE_PERF_TEST_CONTROL };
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
static struct { struct bluebee_perf_config config; struct bluebee_perf_counters counters; } g_perf;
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
''' + print_cfg + send_lc + '''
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
 return 0;
}
'''
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);(p/'check_lc_ch3.c').write_text(code)
            result=subprocess.run(['cc','-std=c99','-DCONFIG_H_',f'-I{app}',str(p/'check_lc_ch3.c'),str(app/'ble_exadv_secondary_gen.c'),'-lm','-o',str(p/'check_lc_ch3')],capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stderr)
            subprocess.run([str(p/'check_lc_ch3')],check=True)
