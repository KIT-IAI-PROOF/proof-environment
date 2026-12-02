""" Version: 23.07.2025
The FileWriter module is a Python Wrapper for PROOF that allows users to write data to a file.
It gets initialized with a file name and path, and can write data to the file in either write or append mode.
The data to be written is set in the `step()` method, and the file is closed in the `finalize()` method.
"""
import argparse
import traceback
import asyncio
import datetime

from proofcore.base import cliargparser
from proofcore.models.SimulationPhase import SimulationPhase
from proofcore.base.basewrapper import BaseWrapper, main
from proofcore.models.BlockStatus import BlockStatus
from proofcore.models.SimulationPhase import SimulationPhase
from proofcore.util.proofLogging import Logger, HandlerType
from sys import exit
from typing import Dict
import os

options, arguments = cliargparser.parse_known_args()

# Use of the custom PROOF logger. Each file has its own logger.
log_file_name = "proof_FileWriterLogger_" + str(options.local_block_id) + ".log"
logger = Logger('FileWriterLogger', handlers = [HandlerType.FILE], logging_dir=options.loggingDir, log_file_name = log_file_name, log_level=options.logLevel).get_logger()

class FileWriter(BaseWrapper):
    def __init__(self, opt=options) -> None:
        logger.debug("options: " + str(opt) + "\n===============================================")
        # output values
        self.communication_point=-1
        self.currentStep = 1
        self.file_name = None      # STEPBASED_STATIC, required input, set in init()
        self.file_path = None      # local path to the file to be written to, set in init()
        self.file = None           # file object, opened in init()
        self.mode = 'w'            # write mode, can be 'w' for write or 'a' for append, set in init()
        self.additionalCRLF = None # if True, an additional Carrage Return and Line Feed will be printed. This can be important when values without CRLF should be written
        self.printCP = 'True'      # if True, the current CommunicationPoint will be printed, too
        self.printTimestamp = None # if True, the current timestamp will be printed, too
        self._additional_crlf = False # internal flag for given worker value
        self._print_ts = False     # internal flag for given worker value
        self._print_cp = False     # internal flag for given worker value

        self.data = ""             # data to be written to the file, set in step()
        #logger.debug("__init__() -> FileWriter initialized \n")

        super(FileWriter, self).__init__(bwoptions=opt)

    async def init(self) -> None:
        logger.debug("initializing FileWriter, Values given:")
        self.file_path = os.path.join(self.userdata_directory, self.file_name)
        parent_path = os.path.dirname(self.file_path)
        if not os.path.exists(parent_path):
            logger.info(f"Parent path '{parent_path}' does not exist, creating folders")
            os.makedirs(name=parent_path, exist_ok=True)
        logger.debug("filename: " + str(self.file_path))
        logger.debug("inputs: " + str(self.inputs))
        logger.debug("outputs: " + str(self.outputs))

        self._additional_crlf = self.additionalCRLF.lower() == "true" if self.additionalCRLF is not None else False
        self._print_cp = self.printCP.lower() == "true" if self.printCP is not None else False
        self._print_ts = self.printTimestamp.lower() == "true" if self.printTimestamp is not None else False
        logger.debug("additionalCRLF: " + str(self._additional_crlf) )
        logger.debug("printCP:        " + str(self._print_cp) )
        logger.debug("printTS:        " + str(self._print_ts) )

        try:
            logger.debug(f"Opening file {os.path.abspath(self.file_path)}")
            self.file = open(self.file_path, self.mode)
            await super(FileWriter, self).init()
        except Exception as e:
            error_txt = "Error opening file '" + str(self.file_path) + "' -> " + str(e) + "\n" + str(traceback.format_exc())
            logger.error(error_txt)
            await self.send_notify(SimulationPhase.INIT, BlockStatus.ERROR_INIT, error_txt)


    async def step(self) -> None:
        self.currentStep += 1
        logger.debug(f"processing STEP(CS: {self.currentStep})")
        try:
            await self.write_data()
            await super(FileWriter, self).send_notify(SimulationPhase.EXECUTE, BlockStatus.EXECUTION_STEP_FINISHED, error_text="")
        except Exception as e:
            error_txt = "Error writing to file '" + str(self.file_path) + "' -> " + str(e) + "\n" + str(traceback.format_exc())
            logger.error(error_txt)
            await self.send_notify(SimulationPhase.EXECUTE, BlockStatus.ERROR_STEP, error_txt)

    async def finalize(self) -> None:
        if self.file is not None:
            if self.data != "":
                try:
                    await self.write_data()
                    await super(FileWriter, self).send_notify(SimulationPhase.FINALIZE, BlockStatus.FINALIZED, error_text="")
                except Exception as e:
                    error_txt = "Error writing to file '" + str(self.file_path) + "' -> " + str(e) + "\n" + str(traceback.format_exc())
                    logger.error(error_txt)
                    await self.send_notify(SimulationPhase.FINALIZE, BlockStatus.ERROR_FINALIZE, error_txt)

            if not self.file.closed:
                self.file.close()
            self.file = None
        await super(FileWriter, self).finalize()

    async def shut_down(self, status=None, error_text="") -> None:
        if self.file is not None:
            if not self.file.closed:
                self.file.close()
            self.file = None
        await super(FileWriter, self).shut_down()

    async def write_data(self) -> None:
        logger.debug(f"processing write_data(CS: {self.currentStep})")
        try:
            if self.data is not None:
                if self._print_ts:
                    self.data = str(datetime.datetime.now().isoformat()) + " " + self.data
                if self._print_cp:
                    self.data = str(self.communication_point) + " " + self.data
                self.file.write(self.data)
                if self._additional_crlf:
                    self.file.write("\n")
                if self.mode == 'a':
                    logger.debug(f"processing STEP; data appended to file '{self.data}'")
                else:
                    logger.debug(f"processing STEP; data written to file '{self.data}'")
                self.data = "" # reset data after writing to file
                await super(FileWriter, self).send_notify(SimulationPhase.EXECUTE, BlockStatus.EXECUTION_STEP_FINISHED, error_text="")
        except Exception as e:
            raise



if __name__ == '__main__':
    try:
        logger.debug("The main method of the file_writer.py gets executed!")
        asyncio.run(main(wrapper=FileWriter()))
    except KeyboardInterrupt:
        exit(0)


