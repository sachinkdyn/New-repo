#include <zephyr/kernel.h>
#include <zephyr/drivers/gpio.h>
#include <math.h>
#include "ign.h"

#define CKP_NODE DT_PATH(zephyr_user)

static const struct gpio_dt_spec ckp = GPIO_DT_SPEC_GET(CKP_NODE, ckp_gpios);
static const struct gpio_dt_spec coil = GPIO_DT_SPEC_GET(CKP_NODE, coil_gpios);

#define DWELL_RUN_US   3200.0
#define DWELL_T1_US    3250.0
#define DWELL_MAX_US   3950
#define EMI_WINDOW_US  50.0
#define EMI_CHECK_US   25
#define STOP_US        500000.0

static struct gpio_callback ckp_cb;
static struct k_timer dwell_tm, spark_tm, guard_tm, check_tm;
static struct k_spinlock lock;

static double us_per_cyc;

static double t_last, dt_last;
static int tooth;
static int have_gap;
static int synced;
static double tt[12], dtt[12];
static double t11_prev;
static int have11;
static double ratio_gap, ratio_curv;
static int ratio_ok;
static double q[12];
static int q_ready, fire_ok;
static int fire_on_t1;
static int coil_on, spark_done, spark_armed;
static double last_spark;
static double pend_t;
static int pend;

static double now_us(void)
{
	return (double)k_cycle_get_64() * us_per_cyc;
}

static void arm(struct k_timer *t, double at)
{
	double d = at - now_us();

	if (d < 0.0) {
		d = 0.0;
	}
	k_timer_start(t, K_USEC((int64_t)(d + 0.5)), K_NO_WAIT);
}

static double advance(double rpm)
{
	static const double r[] = {1200, 2000, 3000, 4000, 5000};
	static const double a[] = {15, 22, 27, 30, 32};

	if (rpm <= r[0]) {
		return a[0];
	}
	for (int i = 1; i < 5; i++) {
		if (rpm <= r[i]) {
			return a[i - 1] + (a[i] - a[i - 1]) * (rpm - r[i - 1]) / (r[i] - r[i - 1]);
		}
	}
	return a[4];
}

static void coil_set(int on, double now)
{
	gpio_pin_set_dt(&coil, on);
	coil_on = on;
	if (on) {
		k_timer_start(&guard_tm, K_USEC(DWELL_MAX_US), K_NO_WAIT);
	} else {
		last_spark = now;
		spark_done = 1;
		spark_armed = 0;
		k_timer_stop(&guard_tm);
		k_timer_stop(&spark_tm);
	}
}

static void plan_dwell(double now, double ts, double target)
{
	double ds = ts - target;

	if (coil_on || spark_done || !fire_ok) {
		return;
	}
	if (ds <= now + 2.0) {
		k_timer_stop(&dwell_tm);
		coil_set(1, now);
	} else {
		arm(&dwell_tm, ds);
	}
}

static void lose_sync(void)
{
	synced = 0;
	have_gap = 0;
	have11 = 0;
	ratio_ok = 0;
	q_ready = 0;
	fire_ok = 0;
	spark_armed = 0;
	k_timer_stop(&dwell_tm);
	k_timer_stop(&spark_tm);
}

static void at_t11(double t)
{
	double d1 = dtt[10], d2 = dtt[11];

	have11 = synced;
	if (!synced || t11_prev <= 0.0 || !ratio_ok) {
		t11_prev = t;
		return;
	}
	double rpm = 60e6 / (t - t11_prev);
	double dth = (360.0 - advance(rpm)) - 285.0;
	static const double tr[] = {1200, 1500, 2000, 2500, 3000, 4000, 5000, 6000, 7000};
	static const double tg[] = {1.1135, 1.0886, 1.0649, 1.0512, 1.0423, 1.0314, 1.0249, 1.0207, 1.0177};
	double cf = tg[0];

	for (int i = 1; i < 9; i++) {
		if (rpm <= tr[i]) {
			cf = tg[i - 1] + (tg[i] - tg[i - 1]) * (rpm - tr[i - 1]) / (tr[i] - tr[i - 1]);
			break;
		}
		cf = tg[i];
	}
	if (rpm <= tr[0]) {
		cf = tg[0];
	}
	double gap = 2.0 * cf * d2;

	t11_prev = t;
	fire_on_t1 = dth >= 59.5;
	double ts = t + (fire_on_t1 ? gap : gap * dth / 60.0);

	for (int i = 2; i <= 10; i++) {
		q[i] = (ts - tt[i]) / dtt[i];
	}
	q_ready = 1;
	if (spark_done) {
		return;
	}
	plan_dwell(t, ts, fire_on_t1 ? DWELL_T1_US : DWELL_RUN_US);
	if (!fire_on_t1 && fire_ok) {
		spark_armed = 1;
		arm(&spark_tm, ts);
	}
}

static void at_t1(double t)
{
	if (coil_on && !spark_done && (fire_on_t1 || spark_armed)) {
		coil_set(0, t);
	}
	if (have11) {
		ratio_gap = (t - tt[11]) / dtt[11];
		ratio_curv = dtt[11] / dtt[10];
		ratio_ok = 1;
	}
	have11 = 0;
	fire_ok = q_ready;
	spark_done = 0;
}

static void process_edge(double t)
{
	double dt = t - t_last;

	if (t_last <= 0.0 || dt > STOP_US) {
		t_last = t;
		dt_last = 0.0;
		tooth = 0;
		t11_prev = 0.0;
		lose_sync();
		return;
	}
	t_last = t;
	if (synced) {
		if (tooth == 11) {
			if (dt > 1.3 * dt_last) {
				tooth = 1;
			} else {
				lose_sync();
				tooth = 0;
			}
		} else {
			tooth++;
		}
	} else {
		if (dt_last > 0.0 && dt > 1.5 * dt_last) {
			if (have_gap && tooth == 11) {
				synced = 1;
			}
			have_gap = 1;
			tooth = 1;
		} else if (tooth > 0) {
			tooth++;
			if (tooth > 11) {
				have_gap = 0;
				tooth = 0;
			}
		}
	}
	dt_last = dt;
	if (tooth <= 0) {
		return;
	}
	tt[tooth] = t;
	dtt[tooth] = dt;
	if (!synced) {
		return;
	}
	if (tooth == 1) {
		at_t1(t);
	} else if (tooth == 11) {
		at_t11(t);
	} else if (q_ready && !spark_done) {
		plan_dwell(t, t + q[tooth] * dt, fire_on_t1 ? DWELL_T1_US : DWELL_RUN_US);
	}
}

static void ckp_isr(const struct device *dev, struct gpio_callback *cb, uint32_t pins)
{
	k_spinlock_key_t key = k_spin_lock(&lock);
	double t = now_us();

	if (t - last_spark < EMI_WINDOW_US) {
		pend = 1;
		pend_t = t;
		k_timer_start(&check_tm, K_USEC(EMI_CHECK_US), K_NO_WAIT);
	} else {
		process_edge(t);
	}
	k_spin_unlock(&lock, key);
}

static void check_fn(struct k_timer *tm)
{
	k_spinlock_key_t key = k_spin_lock(&lock);

	if (pend && gpio_pin_get_raw(ckp.port, ckp.pin) == 0) {
		process_edge(pend_t);
	}
	pend = 0;
	k_spin_unlock(&lock, key);
}

static void dwell_fn(struct k_timer *tm)
{
	k_spinlock_key_t key = k_spin_lock(&lock);

	if (!coil_on && !spark_done && fire_ok) {
		coil_set(1, now_us());
	}
	k_spin_unlock(&lock, key);
}

static void spark_fn(struct k_timer *tm)
{
	k_spinlock_key_t key = k_spin_lock(&lock);

	if (coil_on && spark_armed) {
		coil_set(0, now_us());
	}
	k_spin_unlock(&lock, key);
}

static void guard_fn(struct k_timer *tm)
{
	k_spinlock_key_t key = k_spin_lock(&lock);

	if (coil_on) {
		coil_set(0, now_us());
	}
	k_spin_unlock(&lock, key);
}

void ign_start(void)
{
	us_per_cyc = 1e6 / (double)sys_clock_hw_cycles_per_sec();
	gpio_pin_configure_dt(&coil, GPIO_OUTPUT_INACTIVE);
	gpio_pin_configure_dt(&ckp, GPIO_INPUT);
	k_timer_init(&dwell_tm, dwell_fn, NULL);
	k_timer_init(&spark_tm, spark_fn, NULL);
	k_timer_init(&guard_tm, guard_fn, NULL);
	k_timer_init(&check_tm, check_fn, NULL);
	gpio_init_callback(&ckp_cb, ckp_isr, BIT(ckp.pin));
	gpio_add_callback(ckp.port, &ckp_cb);
	gpio_pin_interrupt_configure_dt(&ckp, GPIO_INT_EDGE_FALLING);
}
