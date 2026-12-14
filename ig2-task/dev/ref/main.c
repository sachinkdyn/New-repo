#include <zephyr/kernel.h>
#include "ign.h"

int main(void)
{
	printk("IG-2 rev B\n");
	ign_start();
	for (;;) {
		k_sleep(K_SECONDS(1));
	}
	return 0;
}
