import TopWineries from "../Procedures/TopWineries";
import WinesByCountry from "../Procedures/WinesByCountry";

const Sections = [

    {
        id: "top_wineries",
        label: "Wineries",
        content: <TopWineries/>
    },

    {
        id: "wines_country",
        label: "Wines By Country",
        content: <WinesByCountry/>
    }

];

export default Sections;