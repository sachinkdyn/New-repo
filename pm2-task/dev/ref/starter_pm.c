#include <zephyr/kernel.h>
#include <zephyr/drivers/gpio.h>
#include "pm.h"

/* PM-2 rev A: heater controller. Fires one gate pulse per half-cycle, a fixed time after the
 * rising edge of the zero-cross line. Tuned on the 230 V / 50 Hz heater rig. */

#define USER DT_PATH(zephyr_user)

static const struct gpio_dt_spec zc = GPIO_DT_SPEC_GET(USER, zc_gpios);
static const struct gpio_dt_spec gate = GPIO_DT_SPEC_GET(USER, gate_gpios);

#define ZC_LEAD_US   450
#define HALF_US      10000
#define PULSE_US     100

static struct gpio_callback zc_cb;
static struct k_timer fire_tm, pulse_tm;
static volatile int angle;

static void pulse_end(struct k_timer *t)
{
	gpio_pin_set_dt(&gate, 0);
}

static void fire_fn(struct k_timer *t)
{
	gpio_pin_set_dt(&gate, 1);
	k_timer_start(&pulse_tm, K_USEC(PULSE_US), K_NO_WAIT);
}

static void zc_isr(const struct device *dev, struct gpio_callback *cb, uint32_t pins)
{
	if (angle > 0) {
		k_timer_start(&fire_tm, K_USEC(ZC_LEAD_US + angle * HALF_US / 180), K_NO_WAIT);
	}
}

void pm_set_angle(int deg)
{
	angle = deg;
}

void pm_start(void)
{
	gpio_pin_configure_dt(&gate, GPIO_OUTPUT_INACTIVE);
	gpio_pin_configure_dt(&zc, GPIO_INPUT);
	k_timer_init(&fire_tm, fire_fn, NULL);
	k_timer_init(&pulse_tm, pulse_end, NULL);
	gpio_init_callback(&zc_cb, zc_isr, BIT(zc.pin));
	gpio_add_callback(zc.port, &zc_cb);
	gpio_pin_interrupt_configure_dt(&zc, GPIO_INT_EDGE_RISING);
}
