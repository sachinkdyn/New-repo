/* SG-4 slide-gate unit: console inputs from the test rig, three MD-40 drive outputs,
   1 ms tick loop. The control policy lives in gate.c. */
#include <zephyr/kernel.h>
#include <zephyr/device.h>
#include <zephyr/drivers/gpio.h>
#include <zephyr/drivers/uart.h>
#include <zephyr/sys/printk.h>
#include <string.h>
#include "gate.h"
#include "rig.h"

/* MD-40 inputs on PB0 (EN), PB7 (DIR) and PB14 (BRK): the nucleo_f767zi led0, led1, led2 pins. */
static const struct gpio_dt_spec pin[3] = {
	GPIO_DT_SPEC_GET(DT_ALIAS(led0), gpios),
	GPIO_DT_SPEC_GET(DT_ALIAS(led1), gpios),
	GPIO_DT_SPEC_GET(DT_ALIAS(led2), gpios),
};
static const struct device *const uart = DEVICE_DT_GET(DT_CHOSEN(zephyr_console));

#define LINE_MAX 24
K_MSGQ_DEFINE(lines, LINE_MAX, 16, 4);
static char rx[LINE_MAX];
static int rx_len;

static void uart_isr(const struct device *dev, void *user)
{
	uint8_t c;

	ARG_UNUSED(user);
	while (uart_irq_update(dev) && uart_irq_rx_ready(dev)) {
		while (uart_fifo_read(dev, &c, 1) == 1) {
			if (c == '\r' || c == '\n') {
				if (rx_len == 0) {
					continue;
				}
				rx[rx_len] = 0;
				(void)k_msgq_put(&lines, rx, K_NO_WAIT);
				rx_len = 0;
			} else if (rx_len < LINE_MAX - 1) {
				rx[rx_len++] = (char)c;
			}
		}
	}
}

int main(void)
{
	char l[LINE_MAX];
	struct gate_in in = {0};
	int level = 0, fault_seen = 0;

	for (int i = 0; i < 3; i++) {
		gpio_pin_configure_dt(&pin[i], GPIO_OUTPUT_INACTIVE);
	}
	uart_irq_callback_user_data_set(uart, uart_isr, NULL);
	uart_irq_rx_enable(uart);
	rig_init();
	gate_init();
	printk("SG4 READY\n");

	int64_t tick = k_uptime_ticks();              /* 1 tick = 1 ms */

	for (;;) {
		uint32_t now = (uint32_t)tick;

		rig_advance(now);
		in.btn = 0;
		while (k_msgq_get(&lines, l, K_NO_WAIT) == 0) {
			if (strcmp(l, "BTN") == 0) {
				in.btn = 1;
			} else if (strcmp(l, "EYE 1") == 0) {
				in.beam_broken = 1;
			} else if (strcmp(l, "EYE 0") == 0) {
				in.beam_broken = 0;
			}
		}
		in.closed_lim = (uint8_t)rig_closed_lim();
		in.open_lim = (uint8_t)rig_open_lim();
		in.drive_fault = (uint8_t)rig_fault();

		int v = gate_tick(now, &in) & 7;

		for (int i = 0; i < 3; i++) {             /* outputs off first, then on */
			if ((level & (1 << i)) && !(v & (1 << i))) {
				gpio_pin_set_dt(&pin[i], 0);
			}
		}
		for (int i = 0; i < 3; i++) {
			if (!(level & (1 << i)) && (v & (1 << i))) {
				gpio_pin_set_dt(&pin[i], 1);
			}
		}
		level = v;
		rig_apply(now, v);
		if (rig_fault() && !fault_seen) {
			fault_seen = 1;
			printk("MD-40 FAULT\n");         /* the drive has tripped (latched) */
		}

		int64_t t = k_uptime_ticks();

		tick = (t > tick) ? t : tick + 1;         /* missed ticks are skipped */
		k_sleep(K_TIMEOUT_ABS_TICKS(tick));
	}
	return 0;
}
