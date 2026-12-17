#include <zephyr/kernel.h>
#include <zephyr/device.h>
#include <zephyr/drivers/uart.h>
#include <zephyr/sys/printk.h>
#include "pm.h"

static const struct device *const uart = DEVICE_DT_GET(DT_CHOSEN(zephyr_console));
K_MSGQ_DEFINE(cmd_q, sizeof(int), 8, 4);
static char line[24];
static int len;

static void parse(void)
{
	int v = 0, i = 1, digits = 0;

	line[len] = 0;
	if (line[0] != 'A') {
		return;
	}
	while (line[i] == ' ') {
		i++;
	}
	while (line[i] >= '0' && line[i] <= '9' && digits < 4) {
		v = v * 10 + (line[i] - '0');
		i++;
		digits++;
	}
	if (digits > 0 && v >= 20 && v <= 160) {
		k_msgq_put(&cmd_q, &v, K_NO_WAIT);
	}
}

static void uart_cb(const struct device *dev, void *user_data)
{
	uint8_t c;

	while (uart_irq_update(dev) && uart_irq_rx_ready(dev)) {
		while (uart_fifo_read(dev, &c, 1) == 1) {
			if (c == '\n' || c == '\r') {
				if (len > 0) {
					parse();
				}
				len = 0;
			} else if (len < (int)sizeof(line) - 1) {
				line[len++] = c;
			}
		}
	}
}

int main(void)
{
	int deg;

	printk("PM-2 phase controller\n");
	pm_start();
	uart_irq_callback_set(uart, uart_cb);
	uart_irq_rx_enable(uart);
	while (1) {
		k_msgq_get(&cmd_q, &deg, K_FOREVER);
		pm_set_angle(deg);
	}
	return 0;
}
