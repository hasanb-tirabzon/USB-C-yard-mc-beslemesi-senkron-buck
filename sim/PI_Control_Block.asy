Version 4
SymbolType BLOCK
RECTANGLE Normal -80 -64 80 64
TEXT 173 -125 Center 2 PI Kontrol &
TEXT 173 -98 Center 2 Soft-Start +
TEXT 174 -73 Center 2 Akim Sinir +
TEXT 171 -48 Center 2 Gate Surucu
SYMATTR Prefix X
SYMATTR Value PI_CTRL_AND_DRV
SYMATTR ModelFile control_blocks.lib
SYMATTR Description Harici PI Gerilim Kontrolcusu, Soft-Start, Akim Sinirlama, Olcum Gurultusu ve Olu Zamanli Gate Surucu
PIN -80 -32 LEFT 8
PINATTR PinName VO_FB
PINATTR SpiceOrder 1
PIN -80 0 LEFT 8
PINATTR PinName IL_SENSE
PINATTR SpiceOrder 2
PIN -80 32 LEFT 8
PINATTR PinName SW
PINATTR SpiceOrder 3
PIN 80 -16 RIGHT 8
PINATTR PinName GH
PINATTR SpiceOrder 4
PIN 80 16 RIGHT 8
PINATTR PinName GL
PINATTR SpiceOrder 5
PIN 0 64 BOTTOM 8
PINATTR PinName GND
PINATTR SpiceOrder 6
