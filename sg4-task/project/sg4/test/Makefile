# Fast host run of src/gate.c with the bench rig (no Renode): make, then ./host example.txt 40
host: host.c ../src/gate.c ../src/rig.c ../src/gate.h ../src/rig.h
	cc -O2 -Wall -I../src -o host host.c ../src/rig.c ../src/gate.c
clean:
	rm -f host
