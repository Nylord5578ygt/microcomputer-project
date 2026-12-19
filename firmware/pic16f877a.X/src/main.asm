; PIC16F877A Electronic DC Load Firmware (Hardware Rev 1.6)
; Fosc = 4.000 MHz (XT), Fcy = 1.000 MHz, Tcy = 1.0 us
; UART: 9600 bps (BRGH=1, SPBRG=25 -> 9615.38 bps, +0.16%)
; Timer1: 1:8 prescaler, preload 0xCF2C -> 100.0 ms tick (10 Hz)
; I2C: SSPADD=9 -> 100.0 kHz (YL-40 PCF8591, write 0x90, ctrl 0x40)
; PWM: Timer2 1:4 prescaler, PR2=255 -> 976.6 Hz on RC2/CCP1

    PROCESSOR 16F877A
    #include <xc.inc>

    CONFIG  FOSC = XT
    CONFIG  WDTE = OFF
    CONFIG  PWRTE = ON
    CONFIG  BOREN = ON
    CONFIG  LVP = OFF
    CONFIG  CPD = OFF
    CONFIG  WRT = OFF
    CONFIG  CP = OFF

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

PIN_BTN_ESTOP   EQU 0
PIN_BTN_START   EQU 1
PIN_RELAY       EQU 2
PIN_LED_ACTIVE  EQU 4
PIN_LED_FAULT   EQU 5
PIN_BUZZER      EQU 6

FLAG_LOAD_ON    EQU 0
FLAG_ESTOP      EQU 1
FLAG_UVLO       EQU 2
FLAG_OVERTEMP   EQU 3
FLAG_PWM_MANUAL EQU 4

SYS_TICK_100MS  EQU 0
SYS_RX_READY    EQU 1
SYS_HW_SYNC     EQU 2

FRAME_START     EQU 0xAA
FRAME_END       EQU 0x55

CMD_SET_CURRENT EQU 0x01
CMD_SET_CUTOFF  EQU 0x02
CMD_SET_LOAD    EQU 0x03
CMD_SET_PWM     EQU 0x04
CMD_CLEAR_FAULT EQU 0x05
CMD_TELEMETRY   EQU 0x81

PCF8591_ADDR    EQU 0x90
PCF8591_DAC_CMD EQU 0x40
DAC_MAX_CODE    EQU 102

TEMP_PWM_MIN    EQU 123
TEMP_PWM_MAX    EQU 225
TEMP_ALARM_L    EQU 246

    PSECT udata_shr,global,class=COMMON,space=1,delta=1
W_COPY:         DS 1
STATUS_COPY:    DS 1
PCLATH_COPY:    DS 1
FSR_COPY:       DS 1

    PSECT udata_bank0,global,class=BANK0,space=1,delta=1
SYS_FLAGS:      DS 1
DEV_FLAGS:      DS 1
PORTB_SHADOW:   DS 1
VIN_H:          DS 1
VIN_L:          DS 1
ISH_H:          DS 1
ISH_L:          DS 1
TMP_H:          DS 1
TMP_L:          DS 1
CUTOFF_H:       DS 1
CUTOFF_L:       DS 1
DAC_TARGET:     DS 1
DAC_ACTIVE:     DS 1
PWM_DUTY:       DS 1
PWM_MAN_VAL:    DS 1
BTN_PREV:       DS 1
RX_STATE:       DS 1
RX_BYTE:        DS 1
RX_CMD:         DS 1
RX_LEN:         DS 1
RX_IDX:         DS 1
RX_CHK:         DS 1
RX_BUF:         DS 8
TX_CHK:         DS 1
TEMP_WORK:      DS 1
DLY_CNT1:       DS 1
DLY_CNT2:       DS 1
I2C_TOUT:       DS 1

    PSECT code,abs,ovrld,delta=2
    ORG 0x0000
ResetVec:
    CLRF    PCLATH
    GOTO    MAIN

    ORG 0x0004
ISR:
    MOVWF   W_COPY
    SWAPF   STATUS, w
    MOVWF   STATUS_COPY
    MOVF    PCLATH, w
    MOVWF   PCLATH_COPY
    MOVF    FSR, w
    MOVWF   FSR_COPY
    CLRF    PCLATH
    CLRF    STATUS

ISR_CheckEstop:
    BTFSS   INTCON, BIT_INTF
    GOTO    ISR_CheckTmr1

    BCF     INTCON, BIT_INTF
    BCF     DEV_FLAGS, FLAG_LOAD_ON
    BSF     DEV_FLAGS, FLAG_ESTOP
    BCF     PORTB_SHADOW, PIN_RELAY
    BCF     PORTB_SHADOW, PIN_LED_ACTIVE
    BSF     PORTB_SHADOW, PIN_LED_FAULT
    BSF     PORTB_SHADOW, PIN_BUZZER
    MOVF    PORTB_SHADOW, w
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
    MOVF    RCREG, w
    MOVF    RCREG, w
    CLRF    RX_STATE
    GOTO    ISR_Restore

ISR_CheckFERR:
    BTFSS   RCSTA, BIT_FERR
    GOTO    ISR_ReadByte
    MOVF    RCREG, w
    CLRF    RX_STATE
    GOTO    ISR_Restore

ISR_ReadByte:
    MOVF    RCREG, w
    MOVWF   RX_BYTE

    BTFSC   SYS_FLAGS, SYS_RX_READY
    GOTO    ISR_Restore

    MOVF    RX_STATE, w
    BTFSC   STATUS, BIT_Z
    GOTO    ISR_RxWaitStart

    SUBLW   1
    BTFSC   STATUS, BIT_Z
    GOTO    ISR_RxWaitCmd

    MOVF    RX_STATE, w
    SUBLW   2
    BTFSC   STATUS, BIT_Z
    GOTO    ISR_RxWaitLen

    MOVF    RX_STATE, w
    SUBLW   3
    BTFSC   STATUS, BIT_Z
    GOTO    ISR_RxWaitPayload

    MOVF    RX_STATE, w
    SUBLW   4
    BTFSC   STATUS, BIT_Z
    GOTO    ISR_RxWaitChk

    MOVF    RX_STATE, w
    SUBLW   5
    BTFSC   STATUS, BIT_Z
    GOTO    ISR_RxWaitEnd

    CLRF    RX_STATE
    GOTO    ISR_Restore

ISR_RxWaitStart:
    MOVF    RX_BYTE, w
    SUBLW   FRAME_START
    BTFSS   STATUS, BIT_Z
    GOTO    ISR_Restore
    MOVLW   1
    MOVWF   RX_STATE
    CLRF    RX_CHK
    GOTO    ISR_Restore

ISR_RxWaitCmd:
    MOVF    RX_BYTE, w
    MOVWF   RX_CMD
    MOVWF   RX_CHK
    MOVLW   2
    MOVWF   RX_STATE
    GOTO    ISR_Restore

ISR_RxWaitLen:
    MOVLW   9
    SUBWF   RX_BYTE, w
    BTFSC   STATUS, BIT_C
    GOTO    ISR_RxReset
    MOVF    RX_BYTE, w
    MOVWF   RX_LEN
    XORWF   RX_CHK, f
    CLRF    RX_IDX
    MOVF    RX_LEN, f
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
    ADDWF   RX_IDX, w
    MOVWF   FSR
    MOVF    RX_BYTE, w
    MOVWF   INDF
    XORWF   RX_CHK, f
    INCF    RX_IDX, f
    MOVF    RX_LEN, w
    SUBWF   RX_IDX, w
    BTFSS   STATUS, BIT_Z
    GOTO    ISR_Restore
    MOVLW   4
    MOVWF   RX_STATE
    GOTO    ISR_Restore

ISR_RxWaitChk:
    MOVF    RX_BYTE, w
    SUBWF   RX_CHK, w
    BTFSS   STATUS, BIT_Z
    GOTO    ISR_RxReset
    MOVLW   5
    MOVWF   RX_STATE
    GOTO    ISR_Restore

ISR_RxWaitEnd:
    CLRF    RX_STATE
    MOVF    RX_BYTE, w
    SUBLW   FRAME_END
    BTFSC   STATUS, BIT_Z
    BSF     SYS_FLAGS, SYS_RX_READY
    GOTO    ISR_Restore

ISR_RxReset:
    CLRF    RX_STATE

ISR_Restore:
    MOVF    FSR_COPY, w
    MOVWF   FSR
    MOVF    PCLATH_COPY, w
    MOVWF   PCLATH
    SWAPF   STATUS_COPY, w
    MOVWF   STATUS
    SWAPF   W_COPY, f
    SWAPF   W_COPY, w
    RETFIE

    ORG 0x0120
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

System_Init:
    BANKSEL TRISA
    MOVLW   0x07
    MOVWF   BANKMASK(TRISA)
    MOVLW   0x03
    MOVWF   BANKMASK(TRISB)
    MOVLW   0x98
    MOVWF   BANKMASK(TRISC)
    CLRF    BANKMASK(TRISD)
    CLRF    BANKMASK(TRISE)

    MOVLW   0x80
    MOVWF   BANKMASK(OPTION_REG)

    MOVLW   0x82
    MOVWF   BANKMASK(ADCON1)

    MOVLW   25
    MOVWF   BANKMASK(SPBRG)
    MOVLW   0x24
    MOVWF   BANKMASK(TXSTA)

    MOVLW   255
    MOVWF   BANKMASK(PR2)

    MOVLW   0x80
    MOVWF   BANKMASK(SSPSTAT)
    MOVLW   9
    MOVWF   BANKMASK(SSPADD)
    CLRF    BANKMASK(SSPCON2)

    MOVLW   0x21
    MOVWF   BANKMASK(PIE1)

    BANKSEL PORTA
    CLRF    PORTA
    CLRF    PORTB
    CLRF    PORTC
    CLRF    PORTD
    CLRF    PORTE

    MOVLW   0x90
    MOVWF   RCSTA
    MOVLW   0x0C
    MOVWF   CCP1CON
    CLRF    CCPR1L
    MOVLW   0x05
    MOVWF   T2CON
    MOVLW   0x28
    MOVWF   SSPCON
    MOVLW   0x41
    MOVWF   ADCON0

    CLRF    PIR1
    CLRF    T1CON
    MOVLW   0xCF
    MOVWF   TMR1H
    MOVLW   0x2C
    MOVWF   TMR1L
    MOVLW   0x30
    MOVWF   T1CON
    BSF     T1CON, BIT_TMR1ON

    CLRF    SYS_FLAGS
    CLRF    DEV_FLAGS
    CLRF    PORTB_SHADOW
    CLRF    VIN_H
    CLRF    VIN_L
    CLRF    ISH_H
    CLRF    ISH_L
    CLRF    TMP_H
    CLRF    TMP_L
    CLRF    CUTOFF_H
    MOVLW   0xC4
    MOVWF   CUTOFF_L
    CLRF    DAC_TARGET
    CLRF    DAC_ACTIVE
    CLRF    PWM_DUTY
    CLRF    PWM_MAN_VAL
    CLRF    RX_STATE
    MOVLW   1
    MOVWF   BTN_PREV
    RETURN

Read_All_ADC:
    BANKSEL ADCON0
    MOVLW   0x41
    MOVWF   ADCON0
    CALL    Delay_25us
    BSF     ADCON0, BIT_GO
Wait_ADC0:
    BTFSC   ADCON0, BIT_GO
    GOTO    Wait_ADC0
    MOVF    ADRESH, w
    ANDLW   0x03
    MOVWF   VIN_H
    BANKSEL ADRESL
    MOVF    BANKMASK(ADRESL), w
    BANKSEL VIN_L
    MOVWF   VIN_L

    MOVLW   0x49
    MOVWF   ADCON0
    CALL    Delay_25us
    BSF     ADCON0, BIT_GO
Wait_ADC1:
    BTFSC   ADCON0, BIT_GO
    GOTO    Wait_ADC1
    MOVF    ADRESH, w
    ANDLW   0x03
    MOVWF   ISH_H
    BANKSEL ADRESL
    MOVF    BANKMASK(ADRESL), w
    BANKSEL ISH_L
    MOVWF   ISH_L

    MOVLW   0x51
    MOVWF   ADCON0
    CALL    Delay_25us
    BSF     ADCON0, BIT_GO
Wait_ADC2:
    BTFSC   ADCON0, BIT_GO
    GOTO    Wait_ADC2
    MOVF    ADRESH, w
    ANDLW   0x03
    MOVWF   TMP_H
    BANKSEL ADRESL
    MOVF    BANKMASK(ADRESL), w
    BANKSEL TMP_L
    MOVWF   TMP_L
    RETURN

Evaluate_Safety:
    BANKSEL TMP_H
    MOVF    TMP_H, f
    BTFSS   STATUS, BIT_Z
    GOTO    Trigger_OverTemp

    MOVLW   TEMP_ALARM_L
    SUBWF   TMP_L, w
    BTFSC   STATUS, BIT_C
    GOTO    Trigger_OverTemp

    BTFSS   DEV_FLAGS, FLAG_LOAD_ON
    RETURN

    MOVF    CUTOFF_H, w
    SUBWF   VIN_H, w
    BTFSS   STATUS, BIT_C
    GOTO    Trigger_UVLO
    BTFSS   STATUS, BIT_Z
    RETURN

    MOVF    CUTOFF_L, w
    SUBWF   VIN_L, w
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

Update_PWM:
    BANKSEL DEV_FLAGS
    BTFSC   DEV_FLAGS, FLAG_OVERTEMP
    GOTO    PWM_SetMax

    BTFSS   DEV_FLAGS, FLAG_PWM_MANUAL
    GOTO    PWM_AutoMode

    MOVF    PWM_MAN_VAL, w
    MOVWF   PWM_DUTY
    GOTO    PWM_WriteReg

PWM_AutoMode:
    MOVF    TMP_H, f
    BTFSS   STATUS, BIT_Z
    GOTO    PWM_SetMax

    MOVLW   TEMP_PWM_MAX
    SUBWF   TMP_L, w
    BTFSC   STATUS, BIT_C
    GOTO    PWM_SetMax

    MOVLW   TEMP_PWM_MIN
    SUBWF   TMP_L, w
    BTFSS   STATUS, BIT_C
    GOTO    PWM_SetOff

    MOVWF   TEMP_WORK
    BCF     STATUS, BIT_C
    RLF     TEMP_WORK, f
    MOVLW   51
    ADDWF   TEMP_WORK, w
    MOVWF   PWM_DUTY
    GOTO    PWM_WriteReg

PWM_SetOff:
    CLRF    PWM_DUTY
    GOTO    PWM_WriteReg

PWM_SetMax:
    MOVLW   255
    MOVWF   PWM_DUTY

PWM_WriteReg:
    MOVF    PWM_DUTY, w
    MOVWF   CCPR1L
    RETURN

Update_Outputs:
    BANKSEL DEV_FLAGS
    CLRF    TEMP_WORK

    MOVF    DEV_FLAGS, w
    ANDLW   0x0E
    BTFSS   STATUS, BIT_Z
    GOTO    Out_FaultState

    BTFSS   DEV_FLAGS, FLAG_LOAD_ON
    GOTO    Out_IdleState

    BSF     TEMP_WORK, PIN_RELAY
    BSF     TEMP_WORK, PIN_LED_ACTIVE
    MOVF    DAC_TARGET, w
    MOVWF   DAC_ACTIVE
    GOTO    Out_Commit

Out_FaultState:
    BCF     DEV_FLAGS, FLAG_LOAD_ON
    BSF     TEMP_WORK, PIN_LED_FAULT
    BSF     TEMP_WORK, PIN_BUZZER
    CLRF    DAC_ACTIVE
    GOTO    Out_Commit

Out_IdleState:
    CLRF    DAC_ACTIVE

Out_Commit:
    MOVF    TEMP_WORK, w
    MOVWF   PORTB_SHADOW
    MOVWF   PORTB
    CALL    PCF8591_WriteDAC
    RETURN

PCF8591_WriteDAC:
    CALL    I2C_Start
    MOVLW   PCF8591_ADDR
    CALL    I2C_Write
    MOVLW   PCF8591_DAC_CMD
    CALL    I2C_Write
    BANKSEL DAC_ACTIVE
    MOVF    DAC_ACTIVE, w
    CALL    I2C_Write
    CALL    I2C_Stop
    RETURN

I2C_Wait:
    BANKSEL I2C_TOUT
    MOVLW   250
    MOVWF   I2C_TOUT
I2C_WaitLoop:
    BANKSEL SSPSTAT
    BTFSC   BANKMASK(SSPSTAT), BIT_RW
    GOTO    I2C_WaitDec
    MOVF    BANKMASK(SSPCON2), w
    ANDLW   0x1F
    BTFSC   STATUS, BIT_Z
    GOTO    I2C_WaitDone
I2C_WaitDec:
    BANKSEL I2C_TOUT
    DECFSZ  I2C_TOUT, f
    GOTO    I2C_WaitLoop
I2C_WaitDone:
    BANKSEL PORTA
    RETURN

I2C_Start:
    CALL    I2C_Wait
    BANKSEL SSPCON2
    BSF     BANKMASK(SSPCON2), BIT_SEN
    CALL    I2C_Wait
    RETURN

I2C_Stop:
    CALL    I2C_Wait
    BANKSEL SSPCON2
    BSF     BANKMASK(SSPCON2), BIT_PEN
    CALL    I2C_Wait
    RETURN

I2C_Write:
    BANKSEL SSPBUF
    MOVWF   SSPBUF
    CALL    I2C_Wait
    RETURN

Check_StartButton:
    BANKSEL PORTB
    MOVLW   0
    BTFSC   PORTB, PIN_BTN_START
    MOVLW   1
    MOVWF   TEMP_WORK

    MOVF    TEMP_WORK, f
    BTFSS   STATUS, BIT_Z
    GOTO    Btn_SaveState

    MOVF    BTN_PREV, f
    BTFSC   STATUS, BIT_Z
    RETURN

    CALL    Delay_20ms
    BANKSEL PORTB
    BTFSC   PORTB, PIN_BTN_START
    RETURN

    CLRF    BTN_PREV

    MOVF    DEV_FLAGS, w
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
    ANDWF   DEV_FLAGS, f
    BCF     DEV_FLAGS, FLAG_LOAD_ON
    CALL    Update_Outputs
    RETURN

Btn_SaveState:
    MOVLW   1
    MOVWF   BTN_PREV
    RETURN

Process_UART_Cmd:
    BANKSEL RX_CMD
    MOVF    RX_CMD, w
    SUBLW   CMD_SET_CURRENT
    BTFSC   STATUS, BIT_Z
    GOTO    Handle_SetCurrent

    MOVF    RX_CMD, w
    SUBLW   CMD_SET_CUTOFF
    BTFSC   STATUS, BIT_Z
    GOTO    Handle_SetCutoff

    MOVF    RX_CMD, w
    SUBLW   CMD_SET_LOAD
    BTFSC   STATUS, BIT_Z
    GOTO    Handle_SetLoad

    MOVF    RX_CMD, w
    SUBLW   CMD_SET_PWM
    BTFSC   STATUS, BIT_Z
    GOTO    Handle_SetPWM

    MOVF    RX_CMD, w
    SUBLW   CMD_CLEAR_FAULT
    BTFSC   STATUS, BIT_Z
    GOTO    Handle_ClearFault
    GOTO    Cmd_Done

Handle_SetCurrent:
    MOVF    RX_LEN, w
    SUBLW   1
    BTFSS   STATUS, BIT_Z
    GOTO    Cmd_Done
    MOVLW   DAC_MAX_CODE
    SUBWF   RX_BUF, w
    BTFSC   STATUS, BIT_C
    GOTO    Cur_ClampMax
    MOVF    RX_BUF, w
    MOVWF   DAC_TARGET
    GOTO    Cmd_ApplyOut
Cur_ClampMax:
    MOVLW   DAC_MAX_CODE
    MOVWF   DAC_TARGET
    GOTO    Cmd_ApplyOut

Handle_SetCutoff:
    MOVF    RX_LEN, w
    SUBLW   2
    BTFSS   STATUS, BIT_Z
    GOTO    Cmd_Done
    MOVF    RX_BUF, w
    ANDLW   0x03
    MOVWF   CUTOFF_H
    MOVF    RX_BUF+1, w
    MOVWF   CUTOFF_L
    GOTO    Cmd_Done

Handle_SetLoad:
    MOVF    RX_LEN, w
    SUBLW   1
    BTFSS   STATUS, BIT_Z
    GOTO    Cmd_Done
    MOVF    RX_BUF, f
    BTFSC   STATUS, BIT_Z
    GOTO    Load_TurnOff
    MOVF    DEV_FLAGS, w
    ANDLW   0x0E
    BTFSS   STATUS, BIT_Z
    GOTO    Cmd_ApplyOut
    BSF     DEV_FLAGS, FLAG_LOAD_ON
    GOTO    Cmd_ApplyOut
Load_TurnOff:
    BCF     DEV_FLAGS, FLAG_LOAD_ON
    GOTO    Cmd_ApplyOut

Handle_SetPWM:
    MOVF    RX_LEN, w
    SUBLW   2
    BTFSS   STATUS, BIT_Z
    GOTO    Cmd_Done
    MOVF    RX_BUF, f
    BTFSC   STATUS, BIT_Z
    GOTO    PWM_SetAutoFlag
    BSF     DEV_FLAGS, FLAG_PWM_MANUAL
    MOVF    RX_BUF+1, w
    MOVWF   PWM_MAN_VAL
    CALL    Update_PWM
    GOTO    Cmd_Done
PWM_SetAutoFlag:
    BCF     DEV_FLAGS, FLAG_PWM_MANUAL
    CALL    Update_PWM
    GOTO    Cmd_Done

Handle_ClearFault:
    MOVF    RX_LEN, f
    BTFSS   STATUS, BIT_Z
    GOTO    Cmd_Done
    MOVLW   0xF1
    ANDWF   DEV_FLAGS, f
    BCF     DEV_FLAGS, FLAG_LOAD_ON

Cmd_ApplyOut:
    CALL    Update_Outputs

Cmd_Done:
    BANKSEL SYS_FLAGS
    BCF     SYS_FLAGS, SYS_RX_READY
    RETURN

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
    MOVF    VIN_H, w
    CALL    UART_SendWithChk
    BANKSEL VIN_L
    MOVF    VIN_L, w
    CALL    UART_SendWithChk
    BANKSEL ISH_H
    MOVF    ISH_H, w
    CALL    UART_SendWithChk
    BANKSEL ISH_L
    MOVF    ISH_L, w
    CALL    UART_SendWithChk
    BANKSEL TMP_H
    MOVF    TMP_H, w
    CALL    UART_SendWithChk
    BANKSEL TMP_L
    MOVF    TMP_L, w
    CALL    UART_SendWithChk
    BANKSEL PWM_DUTY
    MOVF    PWM_DUTY, w
    CALL    UART_SendWithChk
    BANKSEL DEV_FLAGS
    MOVF    DEV_FLAGS, w
    ANDLW   0x1F
    CALL    UART_SendWithChk

    BANKSEL TX_CHK
    MOVF    TX_CHK, w
    CALL    UART_SendByte

    MOVLW   FRAME_END
    CALL    UART_SendByte
    RETURN

UART_SendWithChk:
    BANKSEL TX_CHK
    XORWF   TX_CHK, f
UART_SendByte:
    BANKSEL PIR1
Wait_TXIF:
    BTFSS   PIR1, BIT_TXIF
    GOTO    Wait_TXIF
    MOVWF   TXREG
    RETURN

Delay_25us:
    BANKSEL DLY_CNT1
    MOVLW   8
    MOVWF   DLY_CNT1
Dly25_Loop:
    DECFSZ  DLY_CNT1, f
    GOTO    Dly25_Loop
    RETURN

Delay_5ms:
    BANKSEL DLY_CNT1
    MOVLW   7
    MOVWF   DLY_CNT1
Dly5_Outer:
    MOVLW   238
    MOVWF   DLY_CNT2
Dly5_Inner:
    DECFSZ  DLY_CNT2, f
    GOTO    Dly5_Inner
    DECFSZ  DLY_CNT1, f
    GOTO    Dly5_Outer
    RETURN

Delay_20ms:
    CALL    Delay_5ms
    CALL    Delay_5ms
    CALL    Delay_5ms
    CALL    Delay_5ms
    RETURN

    END ResetVec
