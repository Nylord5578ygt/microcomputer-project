; PIC16F877A Electronic DC Load Firmware (Hardware Rev 2.0 — gpasm / MPASM)
; Fosc = 4.000 MHz (XT), Fcy = 1.000 MHz, Tcy = 1.0 us
; UART: 9600 bps 8N1 (BRGH=1, SPBRG=25 -> 9615.38 bps, +0.16%)
; Timer1: 1:8 prescaler, preload 0xCF2C -> 100.0 ms tick (10 Hz)
; I2C: SSPADD=9 -> 100.0 kHz (YL-40 PCF8591, write 0x90, ctrl 0x40, 0..255 -> 0..4.65V direct IRF540N Gate, Source=GND)
; ADC: AN0=DUT voltage (4.7k/2.2k), AN1=Drain voltage below high-side 1R 5W (4.7k/2.2k), AN2=LM35DZ*2
; Relay (RB2): Active-LOW 5V relay module (RB2=0 -> ON, RB2=1 -> OFF, external R20=10k pull-up)
; PWM: Timer2 1:4 prescaler, PR2=255 -> 976.6 Hz on RC2/CCP1 (LED fan indicator)
; Build (Linux): gpasm -S 2 -o build/main.hex src/main.asm  (or: make -C firmware/pic16f877a.X)

    LIST        P=16F877A, R=DEC
    #include    <p16f877a.inc>
    ERRORLEVEL  -302, -1302

    __CONFIG    _FOSC_XT & _WDTE_OFF & _PWRTE_ON & _BOREN_ON & _LVP_OFF & _CPD_OFF & _WRT_OFF & _DEBUG_OFF & _CP_OFF

;------------------------------------------------------------------------------
; Bit & Pin Definitions
;------------------------------------------------------------------------------
BIT_C           EQU 0
BIT_Z           EQU 2
BIT_TMR1ON      EQU 0
BIT_TMR1IF      EQU 0
BIT_TXIF        EQU 4
BIT_RCIF        EQU 5
BIT_OERR        EQU 1
BIT_FERR        EQU 2
BIT_CREN        EQU 4
BIT_GO          EQU 2
BIT_INTF        EQU 1
BIT_INTE        EQU 4
BIT_PEIE        EQU 6
BIT_GIE         EQU 7
BIT_RW          EQU 2
BIT_SEN         EQU 0
BIT_PEN         EQU 2
BIT_WCOL        EQU 7

PIN_BTN_ESTOP   EQU 0
PIN_BTN_START   EQU 1
PIN_RELAY       EQU 2
PIN_LED_ACTIVE  EQU 4
PIN_LED_FAULT   EQU 5
PIN_BUZZER      EQU 6
RELAY_OFF_MASK  EQU 0x04        ; RB2=1 -> Active-LOW 5V relay OFF (fail-safe)

FLAG_LOAD_ON    EQU 0
FLAG_ESTOP      EQU 1
FLAG_UVLO       EQU 2
FLAG_OVERTEMP   EQU 3
FLAG_PWM_MANUAL EQU 4

SYS_TICK_100MS  EQU 0
SYS_RX_READY    EQU 1
SYS_HW_SYNC     EQU 2

;------------------------------------------------------------------------------
; Protocol & Hardware Constants (Radix = DEC; 0x.. = HEX)
;------------------------------------------------------------------------------
FRAME_START     EQU 0xAA
FRAME_END       EQU 0x55

CMD_SET_CURRENT EQU 0x01
CMD_SET_CUTOFF  EQU 0x02
CMD_SET_LOAD    EQU 0x03
CMD_SET_PWM     EQU 0x04
CMD_CLEAR_FAULT EQU 0x05
CMD_TELEMETRY   EQU 0x81

PCF8591_ADDR    EQU 0x90        ; 7-bit 0x48 << 1 | W(0)
PCF8591_DAC_CMD EQU 0x40        ; Analog Output Enable = 1
DAC_MAX_CODE    EQU 255         ; Full 8-bit 0..255 -> 0..4.65V direct IRF540N Gate

TEMP_PWM_MIN    EQU 123         ; ~30.0 C (AN2: 20 mV/C)
TEMP_PWM_MAX    EQU 225         ; ~55.0 C (100% PWM LED)
TEMP_ALARM_L    EQU 246         ; ~60.1 C over-temperature cut-off

;------------------------------------------------------------------------------
; Shared RAM (0x70-0x7F, accessible from all banks for ISR context save)
;------------------------------------------------------------------------------
    CBLOCK  0x70
        W_COPY
        STATUS_COPY
        PCLATH_COPY
        FSR_COPY
    ENDC

;------------------------------------------------------------------------------
; Bank 0 RAM Variables (0x20-0x6F)
;------------------------------------------------------------------------------
    CBLOCK  0x20
        SYS_FLAGS
        DEV_FLAGS
        PORTB_SHADOW
        VIN_H
        VIN_L
        ISH_H
        ISH_L
        TMP_H
        TMP_L
        CUTOFF_H
        CUTOFF_L
        DAC_TARGET
        DAC_ACTIVE
        PWM_DUTY
        PWM_MAN_VAL
        BTN_PREV
        RX_STATE
        RX_BYTE
        RX_CMD
        RX_LEN
        RX_IDX
        RX_CHK
        RX_BUF:8
        TX_CHK
        TEMP_WORK
        DLY_CNT1
        DLY_CNT2
        I2C_TOUT
    ENDC

;==============================================================================
; Reset & Interrupt Vectors
;==============================================================================
    ORG     0x0000
ResetVec:
    CLRF    PCLATH
    GOTO    MAIN

    ORG     0x0004
ISR:
    MOVWF   W_COPY
    SWAPF   STATUS, W
    CLRF    STATUS              ; Switch cleanly to Bank 0
    MOVWF   STATUS_COPY
    MOVF    PCLATH, W
    MOVWF   PCLATH_COPY
    MOVF    FSR, W
    MOVWF   FSR_COPY
    CLRF    PCLATH

ISR_CheckEstop:
    BTFSS   INTCON, BIT_INTF
    GOTO    ISR_CheckTmr1

    BCF     INTCON, BIT_INTF
    BCF     DEV_FLAGS, FLAG_LOAD_ON
    BSF     DEV_FLAGS, FLAG_ESTOP
    BSF     PORTB_SHADOW, PIN_RELAY     ; Active-LOW relay OFF (+5V)
    BCF     PORTB_SHADOW, PIN_LED_ACTIVE
    BSF     PORTB_SHADOW, PIN_LED_FAULT
    BSF     PORTB_SHADOW, PIN_BUZZER
    MOVF    PORTB_SHADOW, W
    MOVWF   PORTB
    BSF     SYS_FLAGS, SYS_HW_SYNC

ISR_CheckTmr1:
    BTFSS   PIR1, BIT_TMR1IF
    GOTO    ISR_CheckRX

    BCF     PIR1, BIT_TMR1IF
    BCF     T1CON, BIT_TMR1ON
    MOVLW   0xCF
    MOVWF   TMR1H
    MOVLW   0x2C
    MOVWF   TMR1L
    BSF     T1CON, BIT_TMR1ON
    BSF     SYS_FLAGS, SYS_TICK_100MS

ISR_CheckRX:
    BTFSS   PIR1, BIT_RCIF
    GOTO    ISR_Restore

    BTFSS   RCSTA, BIT_OERR
    GOTO    ISR_CheckFERR
    BCF     RCSTA, BIT_CREN
    BSF     RCSTA, BIT_CREN
    MOVF    RCREG, W
    MOVF    RCREG, W
    CLRF    RX_STATE
    GOTO    ISR_Restore

ISR_CheckFERR:
    BTFSS   RCSTA, BIT_FERR
    GOTO    ISR_ReadByte
    MOVF    RCREG, W
    CLRF    RX_STATE
    GOTO    ISR_Restore

ISR_ReadByte:
    MOVF    RCREG, W
    MOVWF   RX_BYTE

    BTFSC   SYS_FLAGS, SYS_RX_READY
    GOTO    ISR_Restore

    MOVF    RX_STATE, W
    BTFSC   STATUS, BIT_Z
    GOTO    ISR_RxWaitStart

    SUBLW   1
    BTFSC   STATUS, BIT_Z
    GOTO    ISR_RxWaitCmd

    MOVF    RX_STATE, W
    SUBLW   2
    BTFSC   STATUS, BIT_Z
    GOTO    ISR_RxWaitLen

    MOVF    RX_STATE, W
    SUBLW   3
    BTFSC   STATUS, BIT_Z
    GOTO    ISR_RxWaitPayload

    MOVF    RX_STATE, W
    SUBLW   4
    BTFSC   STATUS, BIT_Z
    GOTO    ISR_RxWaitChk

    MOVF    RX_STATE, W
    SUBLW   5
    BTFSC   STATUS, BIT_Z
    GOTO    ISR_RxWaitEnd

    CLRF    RX_STATE
    GOTO    ISR_Restore

ISR_RxWaitStart:
    MOVF    RX_BYTE, W
    SUBLW   FRAME_START
    BTFSS   STATUS, BIT_Z
    GOTO    ISR_Restore
    MOVLW   1
    MOVWF   RX_STATE
    CLRF    RX_CHK
    GOTO    ISR_Restore

ISR_RxWaitCmd:
    MOVF    RX_BYTE, W
    MOVWF   RX_CMD
    MOVWF   RX_CHK
    MOVLW   2
    MOVWF   RX_STATE
    GOTO    ISR_Restore

ISR_RxWaitLen:
    MOVLW   9
    SUBWF   RX_BYTE, W
    BTFSC   STATUS, BIT_C
    GOTO    ISR_RxReset
    MOVF    RX_BYTE, W
    MOVWF   RX_LEN
    XORWF   RX_CHK, F
    CLRF    RX_IDX
    MOVF    RX_LEN, F
    BTFSC   STATUS, BIT_Z
    GOTO    ISR_RxToChk
    MOVLW   3
    MOVWF   RX_STATE
    GOTO    ISR_Restore

ISR_RxToChk:
    MOVLW   4
    MOVWF   RX_STATE
    GOTO    ISR_Restore

ISR_RxWaitPayload:
    MOVLW   RX_BUF
    ADDWF   RX_IDX, W
    MOVWF   FSR
    MOVF    RX_BYTE, W
    MOVWF   INDF
    XORWF   RX_CHK, F
    INCF    RX_IDX, F
    MOVF    RX_LEN, W
    SUBWF   RX_IDX, W
    BTFSS   STATUS, BIT_Z
    GOTO    ISR_Restore
    MOVLW   4
    MOVWF   RX_STATE
    GOTO    ISR_Restore

ISR_RxWaitChk:
    MOVF    RX_BYTE, W
    SUBWF   RX_CHK, W
    BTFSS   STATUS, BIT_Z
    GOTO    ISR_RxReset
    MOVLW   5
    MOVWF   RX_STATE
    GOTO    ISR_Restore

ISR_RxWaitEnd:
    CLRF    RX_STATE
    MOVF    RX_BYTE, W
    SUBLW   FRAME_END
    BTFSC   STATUS, BIT_Z
    BSF     SYS_FLAGS, SYS_RX_READY
    GOTO    ISR_Restore

ISR_RxReset:
    CLRF    RX_STATE

ISR_Restore:
    MOVF    FSR_COPY, W
    MOVWF   FSR
    MOVF    PCLATH_COPY, W
    MOVWF   PCLATH
    SWAPF   STATUS_COPY, W
    MOVWF   STATUS
    SWAPF   W_COPY, F
    SWAPF   W_COPY, W
    RETFIE

;==============================================================================
; Main Program
;==============================================================================
MAIN:
    CALL    System_Init
    CALL    Update_Outputs

    BANKSEL INTCON
    CLRF    INTCON
    BSF     INTCON, BIT_INTE
    BSF     INTCON, BIT_PEIE
    BSF     INTCON, BIT_GIE

MainLoop:
    BANKSEL SYS_FLAGS
    BTFSC   SYS_FLAGS, SYS_HW_SYNC
    CALL    Sync_Hardware_Now

    BANKSEL SYS_FLAGS
    BTFSC   SYS_FLAGS, SYS_RX_READY
    CALL    Process_UART_Cmd

    CALL    Check_StartButton

    BANKSEL SYS_FLAGS
    BTFSS   SYS_FLAGS, SYS_TICK_100MS
    GOTO    MainLoop

    BCF     SYS_FLAGS, SYS_TICK_100MS
    CALL    Read_All_ADC
    CALL    Evaluate_Safety
    CALL    Update_PWM
    CALL    Update_Outputs
    CALL    Send_Telemetry
    GOTO    MainLoop

Sync_Hardware_Now:
    BANKSEL SYS_FLAGS
    BCF     SYS_FLAGS, SYS_HW_SYNC
    CALL    Update_Outputs
    RETURN

;------------------------------------------------------------------------------
; Peripheral & State Initialization
;------------------------------------------------------------------------------
System_Init:
    ; Preload PORTB before configuring TRISB so Active-LOW relay (RB2) stays OFF (+5V) with zero glitch
    BANKSEL PORTA
    CLRF    PORTA
    MOVLW   RELAY_OFF_MASK
    MOVWF   PORTB
    MOVWF   PORTB_SHADOW
    CLRF    PORTC
    CLRF    PORTD
    CLRF    PORTE

    BANKSEL TRISA
    MOVLW   0x07                ; RA0..RA2 analog inputs
    MOVWF   TRISA
    MOVLW   0x03                ; RB0 (E-STOP), RB1 (START) inputs; RB2, RB4..RB6 outputs
    MOVWF   TRISB
    MOVLW   0x98                ; RC7 (RX), RC4 (SDA), RC3 (SCL) inputs; RC6 (TX), RC2 (PWM) outputs
    MOVWF   TRISC
    CLRF    TRISD
    CLRF    TRISE

    MOVLW   0x80                ; RBPU=1 (external pull-ups), INTEDG=0 (falling edge on RB0/INT)
    MOVWF   OPTION_REG

    MOVLW   0x82                ; ADFM=1 (right-justified), PCFG=0010 (AN0..AN4 analog, RE digital)
    MOVWF   ADCON1

    MOVLW   25                  ; 4.000 MHz, BRGH=1 -> 9615.38 bps (+0.16%)
    MOVWF   SPBRG
    MOVLW   0x24                ; TXEN=1, SYNC=0, BRGH=1
    MOVWF   TXSTA

    MOVLW   255                 ; PWM period: 4MHz / (4 * 256 * 4) = 976.6 Hz
    MOVWF   PR2

    MOVLW   0x80                ; I2C 100 kHz standard speed (SMP=1)
    MOVWF   SSPSTAT
    MOVLW   9                   ; F_SCL = 4MHz / (4 * (9 + 1)) = 100.0 kHz
    MOVWF   SSPADD
    CLRF    SSPCON2

    MOVLW   0x21                ; RCIE=1 (UART RX), TMR1IE=1 (100 ms tick)
    MOVWF   PIE1

    BANKSEL PORTA
    CLRF    PORTA
    MOVLW   RELAY_OFF_MASK
    MOVWF   PORTB
    CLRF    PORTC
    CLRF    PORTD
    CLRF    PORTE

    MOVLW   0x90                ; SPEN=1, CREN=1
    MOVWF   RCSTA
    MOVLW   0x0C                ; CCP1 PWM mode
    MOVWF   CCP1CON
    CLRF    CCPR1L
    MOVLW   0x05                ; TMR2ON=1, prescaler 1:4
    MOVWF   T2CON
    MOVLW   0x28                ; SSPEN=1, I2C Master mode
    MOVWF   SSPCON
    MOVLW   0x41                ; ADC Fosc/8 (Tad=2.0 us), AN0, ADON=1
    MOVWF   ADCON0

    CLRF    PIR1
    CLRF    T1CON
    MOVLW   0xCF                ; Timer1 100 ms preload (65536 - 12500 = 0xCF2C)
    MOVWF   TMR1H
    MOVLW   0x2C
    MOVWF   TMR1L
    MOVLW   0x30                ; Prescaler 1:8
    MOVWF   T1CON
    BSF     T1CON, BIT_TMR1ON

    CLRF    SYS_FLAGS
    CLRF    DEV_FLAGS
    MOVLW   RELAY_OFF_MASK
    MOVWF   PORTB_SHADOW
    CLRF    VIN_H
    CLRF    VIN_L
    CLRF    ISH_H
    CLRF    ISH_L
    CLRF    TMP_H
    CLRF    TMP_L
    CLRF    CUTOFF_H
    MOVLW   0xC4                ; Default UVLO cut-off: 196 (~3.00 V)
    MOVWF   CUTOFF_L
    CLRF    DAC_TARGET
    CLRF    DAC_ACTIVE
    CLRF    PWM_DUTY
    CLRF    PWM_MAN_VAL
    CLRF    RX_STATE
    MOVLW   1
    MOVWF   BTN_PREV
    RETURN

;------------------------------------------------------------------------------
; ADC Sampling (AN0: V_DUT, AN1: V_DRAIN, AN2: LM35DZ * 2)
;------------------------------------------------------------------------------
Read_All_ADC:
    BANKSEL ADCON0
    MOVLW   0x41                ; Channel AN0
    MOVWF   ADCON0
    CALL    Delay_25us
    BSF     ADCON0, BIT_GO
Wait_ADC0:
    BTFSC   ADCON0, BIT_GO
    GOTO    Wait_ADC0
    MOVF    ADRESH, W
    ANDLW   0x03
    MOVWF   VIN_H
    BANKSEL ADRESL
    MOVF    ADRESL, W
    BANKSEL VIN_L
    MOVWF   VIN_L

    MOVLW   0x49                ; Channel AN1
    MOVWF   ADCON0
    CALL    Delay_25us
    BSF     ADCON0, BIT_GO
Wait_ADC1:
    BTFSC   ADCON0, BIT_GO
    GOTO    Wait_ADC1
    MOVF    ADRESH, W
    ANDLW   0x03
    MOVWF   ISH_H
    BANKSEL ADRESL
    MOVF    ADRESL, W
    BANKSEL ISH_L
    MOVWF   ISH_L

    MOVLW   0x51                ; Channel AN2
    MOVWF   ADCON0
    CALL    Delay_25us
    BSF     ADCON0, BIT_GO
Wait_ADC2:
    BTFSC   ADCON0, BIT_GO
    GOTO    Wait_ADC2
    MOVF    ADRESH, W
    ANDLW   0x03
    MOVWF   TMP_H
    BANKSEL ADRESL
    MOVF    ADRESL, W
    BANKSEL TMP_L
    MOVWF   TMP_L
    RETURN

;------------------------------------------------------------------------------
; Hardware-Priority Over-Temperature and UVLO Safety Checks
;------------------------------------------------------------------------------
Evaluate_Safety:
    BANKSEL TMP_H
    MOVF    TMP_H, F
    BTFSS   STATUS, BIT_Z
    GOTO    Trigger_OverTemp

    MOVLW   TEMP_ALARM_L
    SUBWF   TMP_L, W
    BTFSC   STATUS, BIT_C
    GOTO    Trigger_OverTemp

    BTFSS   DEV_FLAGS, FLAG_LOAD_ON
    RETURN

    MOVF    CUTOFF_H, W
    SUBWF   VIN_H, W
    BTFSS   STATUS, BIT_C
    GOTO    Trigger_UVLO
    BTFSS   STATUS, BIT_Z
    RETURN

    MOVF    CUTOFF_L, W
    SUBWF   VIN_L, W
    BTFSS   STATUS, BIT_C
    GOTO    Trigger_UVLO
    RETURN

Trigger_OverTemp:
    BCF     DEV_FLAGS, FLAG_LOAD_ON
    BSF     DEV_FLAGS, FLAG_OVERTEMP
    RETURN

Trigger_UVLO:
    BCF     DEV_FLAGS, FLAG_LOAD_ON
    BSF     DEV_FLAGS, FLAG_UVLO
    RETURN

;------------------------------------------------------------------------------
; PWM LED (RC2/CCP1) Control — Auto Temperature Ramp or Manual Duty
;------------------------------------------------------------------------------
Update_PWM:
    BANKSEL DEV_FLAGS
    BTFSC   DEV_FLAGS, FLAG_OVERTEMP
    GOTO    PWM_SetMax

    BTFSS   DEV_FLAGS, FLAG_PWM_MANUAL
    GOTO    PWM_AutoMode

    MOVF    PWM_MAN_VAL, W
    MOVWF   PWM_DUTY
    GOTO    PWM_WriteReg

PWM_AutoMode:
    MOVF    TMP_H, F
    BTFSS   STATUS, BIT_Z
    GOTO    PWM_SetMax

    MOVLW   TEMP_PWM_MAX
    SUBWF   TMP_L, W
    BTFSC   STATUS, BIT_C
    GOTO    PWM_SetMax

    MOVLW   TEMP_PWM_MIN
    SUBWF   TMP_L, W
    BTFSS   STATUS, BIT_C
    GOTO    PWM_SetOff

    MOVWF   TEMP_WORK
    BCF     STATUS, BIT_C
    RLF     TEMP_WORK, F
    MOVLW   51
    ADDWF   TEMP_WORK, W
    MOVWF   PWM_DUTY
    GOTO    PWM_WriteReg

PWM_SetOff:
    CLRF    PWM_DUTY
    GOTO    PWM_WriteReg

PWM_SetMax:
    MOVLW   255
    MOVWF   PWM_DUTY

PWM_WriteReg:
    MOVF    PWM_DUTY, W
    MOVWF   CCPR1L
    RETURN

;------------------------------------------------------------------------------
; Commit PORTB (Active-LOW Relay, LEDs, Buzzer) and YL-40 PCF8591 DAC Output
;------------------------------------------------------------------------------
Update_Outputs:
    BANKSEL DEV_FLAGS
    MOVLW   RELAY_OFF_MASK              ; Safe default: Active-LOW relay OFF (RB2=1, +5V)
    MOVWF   TEMP_WORK

    MOVF    DEV_FLAGS, W
    ANDLW   0x0E
    BTFSS   STATUS, BIT_Z
    GOTO    Out_FaultState

    BTFSS   DEV_FLAGS, FLAG_LOAD_ON
    GOTO    Out_IdleState

    BCF     TEMP_WORK, PIN_RELAY        ; Active-LOW relay ON (RB2=0, 0V)
    BSF     TEMP_WORK, PIN_LED_ACTIVE
    MOVF    DAC_TARGET, W
    MOVWF   DAC_ACTIVE
    GOTO    Out_Commit

Out_FaultState:
    BCF     DEV_FLAGS, FLAG_LOAD_ON
    BSF     TEMP_WORK, PIN_RELAY        ; Active-LOW relay OFF (RB2=1, +5V)
    BSF     TEMP_WORK, PIN_LED_FAULT
    BSF     TEMP_WORK, PIN_BUZZER
    CLRF    DAC_ACTIVE
    GOTO    Out_Commit

Out_IdleState:
    BSF     TEMP_WORK, PIN_RELAY        ; Active-LOW relay OFF (RB2=1, +5V)
    CLRF    DAC_ACTIVE

Out_Commit:
    MOVF    TEMP_WORK, W
    MOVWF   PORTB_SHADOW
    MOVWF   PORTB
    CALL    PCF8591_WriteDAC
    RETURN

;------------------------------------------------------------------------------
; Hardware I2C Master Driver for YL-40 PCF8591 (Address 0x48 / Write 0x90)
;------------------------------------------------------------------------------
PCF8591_WriteDAC:
    CALL    I2C_Start
    MOVLW   PCF8591_ADDR
    CALL    I2C_Write
    MOVLW   PCF8591_DAC_CMD
    CALL    I2C_Write
    BANKSEL DAC_ACTIVE
    MOVF    DAC_ACTIVE, W
    CALL    I2C_Write
    CALL    I2C_Stop
    RETURN

I2C_Wait:
    BANKSEL I2C_TOUT
    MOVLW   250
    MOVWF   I2C_TOUT
I2C_WaitLoop:
    BANKSEL SSPSTAT
    BTFSC   SSPSTAT, BIT_RW
    GOTO    I2C_WaitDec
    MOVF    SSPCON2, W
    ANDLW   0x1F
    BTFSC   STATUS, BIT_Z
    GOTO    I2C_WaitDone
I2C_WaitDec:
    BANKSEL I2C_TOUT
    DECFSZ  I2C_TOUT, F
    GOTO    I2C_WaitLoop
I2C_WaitDone:
    BANKSEL PORTA
    RETURN

I2C_Start:
    CALL    I2C_Wait
    BANKSEL SSPCON2
    BSF     SSPCON2, BIT_SEN
    CALL    I2C_Wait
    RETURN

I2C_Stop:
    CALL    I2C_Wait
    BANKSEL SSPCON2
    BSF     SSPCON2, BIT_PEN
    CALL    I2C_Wait
    RETURN

I2C_Write:
    BANKSEL SSPCON
    BCF     SSPCON, BIT_WCOL            ; Clear any write-collision flag before loading SSPBUF
    MOVWF   SSPBUF
    CALL    I2C_Wait
    RETURN

;------------------------------------------------------------------------------
; Local START/STOP & Fault-Clear Pushbutton (RB1, Active-LOW)
;------------------------------------------------------------------------------
Check_StartButton:
    BANKSEL PORTB
    MOVLW   0
    BTFSC   PORTB, PIN_BTN_START
    MOVLW   1
    MOVWF   TEMP_WORK

    MOVF    TEMP_WORK, F
    BTFSS   STATUS, BIT_Z
    GOTO    Btn_SaveState

    MOVF    BTN_PREV, F
    BTFSC   STATUS, BIT_Z
    RETURN

    CALL    Delay_20ms
    BANKSEL PORTB
    BTFSC   PORTB, PIN_BTN_START
    RETURN

    CLRF    BTN_PREV

    MOVF    DEV_FLAGS, W
    ANDLW   0x0E
    BTFSS   STATUS, BIT_Z
    GOTO    Btn_ClearFault

    BTFSC   DEV_FLAGS, FLAG_LOAD_ON
    GOTO    Btn_StopLoad
    BSF     DEV_FLAGS, FLAG_LOAD_ON
    CALL    Update_Outputs
    RETURN

Btn_StopLoad:
    BCF     DEV_FLAGS, FLAG_LOAD_ON
    CALL    Update_Outputs
    RETURN

Btn_ClearFault:
    MOVLW   0xF1
    ANDWF   DEV_FLAGS, F
    BCF     DEV_FLAGS, FLAG_LOAD_ON
    CALL    Update_Outputs
    RETURN

Btn_SaveState:
    MOVLW   1
    MOVWF   BTN_PREV
    RETURN

;------------------------------------------------------------------------------
; Host UART Binary Command Dispatcher
;------------------------------------------------------------------------------
Process_UART_Cmd:
    BANKSEL RX_CMD
    MOVF    RX_CMD, W
    SUBLW   CMD_SET_CURRENT
    BTFSC   STATUS, BIT_Z
    GOTO    Handle_SetCurrent

    MOVF    RX_CMD, W
    SUBLW   CMD_SET_CUTOFF
    BTFSC   STATUS, BIT_Z
    GOTO    Handle_SetCutoff

    MOVF    RX_CMD, W
    SUBLW   CMD_SET_LOAD
    BTFSC   STATUS, BIT_Z
    GOTO    Handle_SetLoad

    MOVF    RX_CMD, W
    SUBLW   CMD_SET_PWM
    BTFSC   STATUS, BIT_Z
    GOTO    Handle_SetPWM

    MOVF    RX_CMD, W
    SUBLW   CMD_CLEAR_FAULT
    BTFSC   STATUS, BIT_Z
    GOTO    Handle_ClearFault
    GOTO    Cmd_Done

Handle_SetCurrent:
    MOVF    RX_LEN, W
    SUBLW   1
    BTFSS   STATUS, BIT_Z
    GOTO    Cmd_Done
    MOVF    RX_BUF, W
    MOVWF   DAC_TARGET
    GOTO    Cmd_ApplyOut

Handle_SetCutoff:
    MOVF    RX_LEN, W
    SUBLW   2
    BTFSS   STATUS, BIT_Z
    GOTO    Cmd_Done
    MOVF    RX_BUF, W
    ANDLW   0x03
    MOVWF   CUTOFF_H
    MOVF    RX_BUF+1, W
    MOVWF   CUTOFF_L
    GOTO    Cmd_Done

Handle_SetLoad:
    MOVF    RX_LEN, W
    SUBLW   1
    BTFSS   STATUS, BIT_Z
    GOTO    Cmd_Done
    MOVF    RX_BUF, F
    BTFSC   STATUS, BIT_Z
    GOTO    Load_TurnOff
    MOVF    DEV_FLAGS, W
    ANDLW   0x0E
    BTFSS   STATUS, BIT_Z
    GOTO    Cmd_ApplyOut
    BSF     DEV_FLAGS, FLAG_LOAD_ON
    GOTO    Cmd_ApplyOut
Load_TurnOff:
    BCF     DEV_FLAGS, FLAG_LOAD_ON
    GOTO    Cmd_ApplyOut

Handle_SetPWM:
    MOVF    RX_LEN, W
    SUBLW   2
    BTFSS   STATUS, BIT_Z
    GOTO    Cmd_Done
    MOVF    RX_BUF, F
    BTFSC   STATUS, BIT_Z
    GOTO    PWM_SetAutoFlag
    BSF     DEV_FLAGS, FLAG_PWM_MANUAL
    MOVF    RX_BUF+1, W
    MOVWF   PWM_MAN_VAL
    CALL    Update_PWM
    GOTO    Cmd_Done
PWM_SetAutoFlag:
    BCF     DEV_FLAGS, FLAG_PWM_MANUAL
    CALL    Update_PWM
    GOTO    Cmd_Done

Handle_ClearFault:
    MOVF    RX_LEN, F
    BTFSS   STATUS, BIT_Z
    GOTO    Cmd_Done
    MOVLW   0xF1
    ANDWF   DEV_FLAGS, F
    BCF     DEV_FLAGS, FLAG_LOAD_ON

Cmd_ApplyOut:
    CALL    Update_Outputs

Cmd_Done:
    BANKSEL SYS_FLAGS
    BCF     SYS_FLAGS, SYS_RX_READY
    RETURN

;------------------------------------------------------------------------------
; 10 Hz Binary Telemetry Transmitter ([0xAA][0x81][0x08][8B][CHK][0x55])
;------------------------------------------------------------------------------
Send_Telemetry:
    BANKSEL TX_CHK
    CLRF    TX_CHK

    MOVLW   FRAME_START
    CALL    UART_SendByte

    MOVLW   CMD_TELEMETRY
    CALL    UART_SendWithChk
    MOVLW   8
    CALL    UART_SendWithChk

    BANKSEL VIN_H
    MOVF    VIN_H, W
    CALL    UART_SendWithChk
    BANKSEL VIN_L
    MOVF    VIN_L, W
    CALL    UART_SendWithChk
    BANKSEL ISH_H
    MOVF    ISH_H, W
    CALL    UART_SendWithChk
    BANKSEL ISH_L
    MOVF    ISH_L, W
    CALL    UART_SendWithChk
    BANKSEL TMP_H
    MOVF    TMP_H, W
    CALL    UART_SendWithChk
    BANKSEL TMP_L
    MOVF    TMP_L, W
    CALL    UART_SendWithChk
    BANKSEL PWM_DUTY
    MOVF    PWM_DUTY, W
    CALL    UART_SendWithChk
    BANKSEL DEV_FLAGS
    MOVF    DEV_FLAGS, W
    ANDLW   0x1F
    CALL    UART_SendWithChk

    BANKSEL TX_CHK
    MOVF    TX_CHK, W
    CALL    UART_SendByte

    MOVLW   FRAME_END
    CALL    UART_SendByte
    RETURN

UART_SendWithChk:
    BANKSEL TX_CHK
    XORWF   TX_CHK, F
UART_SendByte:
    BANKSEL PIR1
Wait_TXIF:
    BTFSS   PIR1, BIT_TXIF
    GOTO    Wait_TXIF
    MOVWF   TXREG
    RETURN

;------------------------------------------------------------------------------
; Blocking Delay Subroutines (Fosc = 4.000 MHz -> Tcy = 1.0 us)
;------------------------------------------------------------------------------
Delay_25us:
    BANKSEL DLY_CNT1
    MOVLW   8                   ; 8 * 3 + overhead ~= 28 us (>= 20 us ADC Tacq)
    MOVWF   DLY_CNT1
Dly25_Loop:
    DECFSZ  DLY_CNT1, F
    GOTO    Dly25_Loop
    RETURN

Delay_5ms:
    BANKSEL DLY_CNT1
    MOVLW   7                   ; 7 * (238 * 3) ~= 5000 us
    MOVWF   DLY_CNT1
Dly5_Outer:
    MOVLW   238
    MOVWF   DLY_CNT2
Dly5_Inner:
    DECFSZ  DLY_CNT2, F
    GOTO    Dly5_Inner
    DECFSZ  DLY_CNT1, F
    GOTO    Dly5_Outer
    RETURN

Delay_20ms:
    CALL    Delay_5ms
    CALL    Delay_5ms
    CALL    Delay_5ms
    CALL    Delay_5ms
    RETURN

    END
