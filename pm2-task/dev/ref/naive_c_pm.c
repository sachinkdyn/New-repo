#include <zephyr/kernel.h>
#include <zephyr/drivers/gpio.h>
#include "pm.h"

#define USER DT_PATH(zephyr_user)

static const struct gpio_dt_spec zc = GPIO_DT_SPEC_GET(USER, zc_gpios);
static const struct gpio_dt_spec sense = GPIO_DT_SPEC_GET(USER, sense_gpios);
static const struct gpio_dt_spec gate = GPIO_DT_SPEC_GET(USER, gate_gpios);

#define PULSE_US      60
#define GLITCH_US     200.0
#define ABSENT_US     2000

static struct gpio_callback zc_cb, sense_cb;
static struct k_timer fire_tm, pulse_tm, absent_tm;
static struct k_spinlock lock;
static double us_per_cyc;

static volatile int angle;
static double rise_t;
static int rise_ok;
static double mid[3];
static int nmid;
static int waiting;
static int pulsing;
static int retries;

static double now_us(void)
{
	return (double)k_cycle_get_64() * us_per_cyc;
}

static void reset_ref(void)
{
	nmid = 0;
	waiting = 0;
	k_timer_stop(&fire_tm);
}

static void pulse(void)
{
	if (pulsing) {
		return;
	}
	pulsing = 1;
	gpio_pin_set_dt(&gate, 1);
	k_timer_start(&pulse_tm, K_USEC(PULSE_US), K_NO_WAIT);
}

static void pulse_end(struct k_timer *t)
{
	gpio_pin_set_dt(&gate, 0);
	pulsing = 0;
}

static void fire_fn(struct k_timer *t)
{
	k_spinlock_key_t key = k_spin_lock(&lock);

	if (gpio_pin_get_dt(&sense) && retries < 8) {
		retries++;
		pulse();
		k_timer_start(&fire_tm, K_USEC(150), K_NO_WAIT);
	} else {
		retries = 0;
		pulse();
	}
	k_spin_unlock(&lock, key);
}

static void absent_fn(struct k_timer *t)
{
	k_spinlock_key_t key = k_spin_lock(&lock);

	if (gpio_pin_get_dt(&zc)) {
		rise_ok = 0;
		reset_ref();
	}
	k_spin_unlock(&lock, key);
}

static void zc_isr(const struct device *dev, struct gpio_callback *cb, uint32_t pins)
{
	k_spinlock_key_t key = k_spin_lock(&lock);
	double t = now_us();

	if (gpio_pin_get_dt(&zc)) {
		rise_t = t;
		rise_ok = 1;
		waiting = 0;
		k_timer_start(&absent_tm, K_USEC(ABSENT_US), K_NO_WAIT);
	} else if (rise_ok) {
		double w = t - rise_t;

		rise_ok = 0;
		k_timer_stop(&absent_tm);
		if (w >= GLITCH_US && w < ABSENT_US) {
			mid[2] = mid[1];
			mid[1] = mid[0];
			mid[0] = 0.5 * (rise_t + t);
			if (nmid < 3) {
				nmid++;
			}
			if (nmid >= 3 && angle > 0) {
				double z = (3.0 * mid[0] + 2.0 * mid[1] - mid[2]) / 4.0;
				double h = (mid[0] - mid[2]) / 2.0;
				double tc = z + angle / 180.0 * h;
				double d = tc - now_us();

				k_timer_start(&fire_tm, K_USEC((int64_t)(d > 0.0 ? d + 0.5 : 0.0)), K_NO_WAIT);
			}
		} else if (w >= ABSENT_US) {
			reset_ref();
		}
	}
	k_spin_unlock(&lock, key);
}

static void sense_isr(const struct device *dev, struct gpio_callback *cb, uint32_t pins)
{
	k_spinlock_key_t key = k_spin_lock(&lock);

	if (waiting && !gpio_pin_get_dt(&sense)) {
		waiting = 0;
		pulse();
	}
	k_spin_unlock(&lock, key);
}

void pm_set_angle(int deg)
{
	angle = deg;
}

void pm_start(void)
{
	us_per_cyc = 1e6 / (double)sys_clock_hw_cycles_per_sec();
	gpio_pin_configure_dt(&gate, GPIO_OUTPUT_INACTIVE);
	gpio_pin_configure_dt(&zc, GPIO_INPUT);
	gpio_pin_configure_dt(&sense, GPIO_INPUT);
	k_timer_init(&fire_tm, fire_fn, NULL);
	k_timer_init(&pulse_tm, pulse_end, NULL);
	k_timer_init(&absent_tm, absent_fn, NULL);
	gpio_init_callback(&zc_cb, zc_isr, BIT(zc.pin));
	gpio_add_callback(zc.port, &zc_cb);
	gpio_pin_interrupt_configure_dt(&zc, GPIO_INT_EDGE_BOTH);
	gpio_init_callback(&sense_cb, sense_isr, BIT(sense.pin));
	gpio_add_callback(sense.port, &sense_cb);
	gpio_pin_interrupt_configure_dt(&sense, GPIO_INT_EDGE_FALLING);
}
